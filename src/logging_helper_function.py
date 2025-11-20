import logging

# Color codes for terminal output
COLOR_INPUT = "\033[92m"  # Green for inputs
COLOR_OUTPUT = "\033[94m"  # Blue for outputs
COLOR_INFO = "\033[93m"  # Yellow for info/default logs
COLOR_ERROR = "\033[91m"  # Red for errors
COLOR_WORKFLOW = "\033[96m"  # Cyan for workflow markers
COLOR_RESET = "\033[0m"  # Reset color

# Setup logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('workflow.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def print_input(text: str):
    """Print input-related messages in green"""
    print(f"{COLOR_INPUT}[INPUT] {text}{COLOR_RESET}")
    logger.info(f"[INPUT] {text}")

def print_output(text: str):
    """Print output-related messages in blue"""
    print(f"{COLOR_OUTPUT}[OUTPUT] {text}{COLOR_RESET}")
    logger.info(f"[OUTPUT] {text}")

def print_info(text: str):
    """Print info messages in yellow"""
    print(f"{COLOR_INFO}[INFO] {text}{COLOR_RESET}")
    logger.info(f"[INFO] {text}")

def print_error(text: str):
    """Print error messages in red"""
    print(f"{COLOR_ERROR}[ERROR] {text}{COLOR_RESET}")
    logger.error(f"[ERROR] {text}")

def print_workflow(text: str):
    """Print workflow markers in cyan"""
    print(f"{COLOR_WORKFLOW}[WORKFLOW] {text}{COLOR_RESET}")
    logger.info(f"[WORKFLOW] {text}")

def print_warning(text: str):
    """Print warning messages in yellow"""
    print(f"{COLOR_INFO}[WARNING] {text}{COLOR_RESET}")
    logger.warning(f"[WARNING] {text}")