"""FastAPI application for TCS Financial Forecasting Agent."""

from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, WebSocket, WebSocketDisconnect
from contextlib import asynccontextmanager
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, Set
from datetime import datetime
import time
import logging
import json
import asyncio
from sqlalchemy.orm import Session
from database import init_db, get_db, get_db_optional, ForecastRequest, SessionLocal
from agent import ForecastAgent

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager."""
    global _app_instance
    _app_instance = app
    # Store event loop for background thread access
    try:
        app.state.event_loop = asyncio.get_running_loop()
    except RuntimeError:
        app.state.event_loop = None
    try:
        init_db()
    except Exception as e:
        logger.warning(f"Database initialization failed: {e}. Application will continue without database.")
    yield


# Initialize FastAPI app
app = FastAPI(
    title="TCS Financial Forecasting Agent",
    description="AI agent for generating business outlook forecasts for TCS",
    version="1.0.0",
    lifespan=lifespan,
)

# Initialize agent
forecast_agent = ForecastAgent()

# Store app reference for event loop access
_app_instance = None

# WebSocket connections manager for real-time notifications
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, Set[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, request_id: int):
        await websocket.accept()
        if request_id not in self.active_connections:
            self.active_connections[request_id] = set()
        self.active_connections[request_id].add(websocket)
        logger.info(f"WebSocket connected for request {request_id}")
    
    def disconnect(self, websocket: WebSocket, request_id: int):
        if request_id in self.active_connections:
            self.active_connections[request_id].discard(websocket)
            if not self.active_connections[request_id]:
                del self.active_connections[request_id]
        logger.info(f"WebSocket disconnected for request {request_id}")
    
    async def send_notification(self, request_id: int, message: dict):
        if request_id in self.active_connections:
            disconnected = set()
            for connection in self.active_connections[request_id]:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logger.warning(f"Failed to send notification to WebSocket: {e}")
                    disconnected.add(connection)
            
            # Remove disconnected connections
            for conn in disconnected:
                self.active_connections[request_id].discard(conn)
            
            if not self.active_connections[request_id]:
                del self.active_connections[request_id]

manager = ConnectionManager()


async def notify_websockets(request_id: int, status: str, has_result: bool = False):
    """Notify all WebSocket connections for a request about status change."""
    try:
        message = {
            "request_id": request_id,
            "status": status,
            "is_complete": status in ["completed", "error"],
            "has_result": has_result,
            "timestamp": datetime.utcnow().isoformat(),
            "message": f"Request {request_id} status changed to {status}"
        }
        await manager.send_notification(request_id, message)
    except Exception as e:
        logger.warning(f"Failed to send WebSocket notification: {e}")


def process_forecast_background(request_id: int, task: str):
    """
    Background task to process forecast generation.
    This runs in a separate thread so it doesn't block the event loop.
    """
    db = SessionLocal()
    start_time = time.time()
    
    try:
        # Get the request from database
        db_request = db.query(ForecastRequest).filter(ForecastRequest.id == request_id).first()
        if not db_request:
            logger.error(f"Request {request_id} not found in database")
            return
        
        try:
            # Generate forecast (this is the blocking operation)
            result = forecast_agent.generate_forecast(task=task)
            processing_time = time.time() - start_time
            
            # Update database with results
            try:
                final_status = result.get("status", "completed")
                db_request.status = final_status
                db_request.response_json = result.get("forecast")
                db_request.processing_time_seconds = int(processing_time)
                
                if final_status == "error":
                    db_request.error_message = result.get("error", "Unknown error")
                
                db.commit()
            except Exception as db_error:
                logger.error(f"Failed to commit results to database: {str(db_error)}", exc_info=True)
                try:
                    db.rollback()
                    # Try to update with error status
                    db_request.status = "error"
                    db_request.error_message = f"Database error: {str(db_error)}"
                    db.commit()
                except Exception as rollback_error:
                    logger.error(f"Failed to rollback and update error status: {str(rollback_error)}", exc_info=True)
                    try:
                        db.rollback()
                    except:
                        pass
                raise  # Re-raise the original error to be caught by outer handler
            logger.info(f"Forecast request {request_id} completed successfully in {processing_time:.2f} seconds")
            
            # Notify WebSocket connections (run in async context from background thread)
            try:
                # Get the main event loop from the app
                if _app_instance is not None:
                    loop = _app_instance.state.event_loop
                    if loop and loop.is_running():
                        asyncio.run_coroutine_threadsafe(
                            notify_websockets(request_id, final_status, has_result=True), 
                            loop
                        )
            except Exception as e:
                logger.warning(f"Failed to send WebSocket notification: {e}")
            
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Error processing forecast for request {request_id}: {str(e)}", exc_info=True)
            
            # Update database with error
            try:
                # Rollback any pending transaction first
                db.rollback()
                # Refresh the request object
                db.refresh(db_request)
                
                db_request.status = "error"
                db_request.error_message = str(e)
                db_request.processing_time_seconds = int(processing_time)
                db.commit()
            except Exception as db_error:
                logger.error(f"Failed to update database with error status: {str(db_error)}", exc_info=True)
                try:
                    db.rollback()
                except:
                    pass
            
            # Notify WebSocket connections
            try:
                if _app_instance is not None:
                    loop = _app_instance.state.event_loop
                    if loop and loop.is_running():
                        asyncio.run_coroutine_threadsafe(
                            notify_websockets(request_id, "error", has_result=False), 
                            loop
                        )
            except Exception as e:
                logger.warning(f"Failed to send WebSocket notification: {e}")
            
    except Exception as e:
        logger.error(f"Database error while processing forecast {request_id}: {str(e)}", exc_info=True)
        try:
            db.rollback()
        except:
            pass
    finally:
        db.close()


class ForecastRequestModel(BaseModel):
    """Request model for forecast generation."""

    task: str = Field(
        description="The analytical task to perform. Example: 'Analyze the financial reports and transcripts for the last three quarters and provide a qualitative forecast for the upcoming quarter.'",
        json_schema_extra={
            "example": "Analyze the financial reports and transcripts for the last three quarters and provide a qualitative forecast for the upcoming quarter. Your forecast must identify key financial trends (e.g., revenue growth, margin pressure), summarize management's stated outlook, and highlight any significant risks or opportunities mentioned."
        }
    )


class ForecastResponse(BaseModel):
    """Response model for forecast generation."""

    request_id: int
    status: str
    forecast: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    processing_time_seconds: Optional[float] = None
    timestamp: datetime
    message: Optional[str] = None


class RequestStatusResponse(BaseModel):
    """Response model for request status check."""
    
    request_id: int
    status: str  # "processing", "completed", "error"
    is_complete: bool
    has_result: bool
    error_message: Optional[str] = None
    timestamp: datetime
    processing_time_seconds: Optional[int] = None


@app.post("/forecast", response_model=ForecastResponse)
async def generate_forecast(
    request: ForecastRequestModel, 
    background_tasks: BackgroundTasks,
    db: Optional[Session] = Depends(get_db_optional)
):
    """
    Generate a financial forecast for TCS.
    Returns immediately with a request_id. The forecast is processed in the background.
    Use /requests/{request_id} to check the status and get results.
    """
    db_request = None
    request_id = 0

    # Try to save to database if available
    if db is not None:
        try:
            db_request = ForecastRequest(
                request_text=request.task, status="processing", timestamp=datetime.utcnow().isoformat()
            )
            db.add(db_request)
            db.commit()
            db.refresh(db_request)
            request_id = db_request.id
            logger.info(f"Created forecast request {request_id} in database")
        except Exception as e:
            logger.warning(f"Failed to save request to database: {e}. Continuing without database logging.")
            db = None
    
    # If database is not available, we can't track the request
    if db is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not available. Please ensure MySQL is running and accessible."
        )

    # Add background task to process the forecast
    background_tasks.add_task(process_forecast_background, request_id, request.task)
    logger.info(f"Added background task for forecast request {request_id}")

    # Return immediately with processing status
    return ForecastResponse(
        request_id=request_id,
        status="processing",
        forecast=None,
        error_message=None,
        processing_time_seconds=None,
        timestamp=datetime.utcnow().isoformat(),
        message=f"Forecast request {request_id} is being processed. Check status at /requests/{request_id}/status or connect to WebSocket at /ws/{request_id} for real-time updates."
    )


@app.get("/requests")
async def get_requests(limit: int = 10, db: Session = Depends(get_db)):
    """Get recent forecast requests."""
    requests = (
        db.query(ForecastRequest)
        .order_by(ForecastRequest.timestamp.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "id": req.id,
            "request_text": req.request_text,
            "timestamp": req.timestamp,
            "status": req.status,
            "processing_time_seconds": req.processing_time_seconds,
        }
        for req in requests
    ]


@app.get("/requests/{request_id}/status", response_model=RequestStatusResponse)
async def get_request_status(request_id: int, db: Session = Depends(get_db)):
    """
    Get the status of a specific forecast request.
    Lightweight endpoint for polling to check if request is complete.
    Returns is_complete=true when status is 'completed' or 'error'.
    """
    request = db.query(ForecastRequest).filter(ForecastRequest.id == request_id).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    is_complete = request.status in ["completed", "error"]
    has_result = request.response_json is not None or request.error_message is not None

    return RequestStatusResponse(
        request_id=request.id,
        status=request.status,
        is_complete=is_complete,
        has_result=has_result,
        error_message=request.error_message,
        timestamp=request.timestamp,
        processing_time_seconds=request.processing_time_seconds,
    )


@app.get("/requests/{request_id}")
async def get_request(request_id: int, db: Session = Depends(get_db)):
    """Get a specific forecast request and its full response (including forecast data)."""
    request = db.query(ForecastRequest).filter(ForecastRequest.id == request_id).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    return {
        "id": request.id,
        "request_text": request.request_text,
        "timestamp": request.timestamp,
        "status": request.status,
        "response_json": request.response_json,
        "error_message": request.error_message,
        "processing_time_seconds": request.processing_time_seconds,
    }


@app.websocket("/ws/{request_id}")
async def websocket_endpoint(websocket: WebSocket, request_id: int):
    """
    WebSocket endpoint for real-time status updates.
    Connect to this endpoint to receive notifications when the request status changes.
    
    Example: ws://127.0.0.1:9090/ws/1
    
    The server will send JSON messages when status changes:
    {
        "request_id": 1,
        "status": "completed",
        "is_complete": true,
        "has_result": true,
        "timestamp": "2024-01-01T12:00:00",
        "message": "Request 1 status changed to completed"
    }
    """
    await manager.connect(websocket, request_id)
    
    # Send initial status
    db = SessionLocal()
    try:
        request = db.query(ForecastRequest).filter(ForecastRequest.id == request_id).first()
        if request:
            initial_message = {
                "request_id": request_id,
                "status": request.status,
                "is_complete": request.status in ["completed", "error"],
                "has_result": request.response_json is not None or request.error_message is not None,
                "timestamp": request.timestamp.isoformat(),
                "message": f"Current status: {request.status}"
            }
            await websocket.send_json(initial_message)
        else:
            await websocket.send_json({
                "request_id": request_id,
                "status": "not_found",
                "is_complete": True,
                "has_result": False,
                "error": "Request not found"
            })
    except Exception as e:
        logger.error(f"Error sending initial WebSocket status: {e}")
    finally:
        db.close()
    
    # Keep connection alive and wait for notifications
    try:
        while True:
            # Wait for client messages (ping/pong or disconnect)
            try:
                data = await websocket.receive_text()
                # Echo back or handle ping
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
            except WebSocketDisconnect:
                break
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, request_id)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "TCS Financial Forecasting Agent"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=9090)
