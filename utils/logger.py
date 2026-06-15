"""
LLM Pipeline Logger Module
=========================
A centralized logging system for tracking LLM API calls, responses, and performance metrics.
Logs are saved to the logs directory with timestamps.
"""

import logging
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
import time


class LLMPipelineLogger:
    """
    A specialized logger for LLM pipeline operations.
    Handles logging of API calls, responses, token usage, and timing information.
    """
    
    def __init__(self, name: str, log_dir: str = "logs"):
        """
        Initialize the logger for a specific pipeline step.
        
        Args:
            name: Name of the pipeline step (e.g., 'Step_1_Summary')
            log_dir: Directory to save log files
        """
        self.name = name
        self.log_dir = log_dir
        self.logger = self._setup_logger()
        self.request_start_time = None
        
    def _setup_logger(self) -> logging.Logger:
        """
        Set up the logger with file and console handlers.
        
        Returns:
            Configured logger instance
        """
        # Create logs directory if it doesn't exist
        os.makedirs(self.log_dir, exist_ok=True)
        
        # Create logger
        logger = logging.getLogger(self.name)
        logger.setLevel(logging.DEBUG)
        
        # Avoid duplicate handlers
        if logger.handlers:
            return logger
        
        # Create file handler with timestamp in filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(self.log_dir, f"{self.name}_{timestamp}.log")
        file_handler = logging.FileHandler(file_path)
        file_handler.setLevel(logging.DEBUG)
        
        # Create console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # Add handlers to logger
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger
    
    def log_start(self, message: str = None):
        """
        Log the start of a process and record start time.
        
        Args:
            message: Optional custom start message
        """
        if message is None:
            message = f"--- Starting {self.name} ---"
        self.logger.info(message)
        self.request_start_time = time.time()
    
    def log_request_sent(self, provider: str, model: str, 
                        message_count: int = None, payload_size: int = None):
        """
        Log when an LLM request is sent.
        
        Args:
            provider: LLM provider name (e.g., 'openai', 'deepseek')
            model: Model name being used
            message_count: Number of messages in the request
            payload_size: Size of the payload in characters
        """
        log_msg = f"Sending request to {provider} ({model})"
        if message_count is not None:
            log_msg += f" with {message_count} messages"
        if payload_size is not None:
            log_msg += f" (payload size: {payload_size} chars)"
        
        self.logger.info(log_msg)
        
        # Log time elapsed since start
        if self.request_start_time:
            elapsed = time.time() - self.request_start_time
            self.logger.debug(f"Time to prepare request: {elapsed:.2f}s")
    
    def log_request_config(self, config: Dict[str, Any]):
        """
        Log the request configuration details.
        
        Args:
            config: Dictionary containing request configuration (temperature, max_tokens, etc.)
        """
        self.logger.info("=== Request Configuration ===")
        
        # Define the order and formatting for common parameters
        param_order = ["model", "temperature", "max_tokens", "top_p", "top_k", 
                      "stream", "response_format", "seed", "frequency_penalty", 
                      "presence_penalty", "stop"]
        
        # Log parameters in order
        for param in param_order:
            if param in config:
                value = config[param]
                if param == "response_format" and isinstance(value, dict):
                    self.logger.info(f"{param}: {json.dumps(value)}")
                else:
                    self.logger.info(f"{param}: {value}")
        
        # Log any additional parameters not in the standard list
        extra_params = set(config.keys()) - set(param_order)
        for param in sorted(extra_params):
            value = config[param]
            if isinstance(value, (dict, list)):
                self.logger.info(f"{param}: {json.dumps(value)}")
            else:
                self.logger.info(f"{param}: {value}")
        
        self.logger.info("=== End Request Configuration ===")
    
    def log_response_received(self, success: bool = True, error_msg: str = None):
        """
        Log when an LLM response is received.
        
        Args:
            success: Whether the request was successful
            error_msg: Error message if request failed
        """
        if success:
            self.logger.info("Response received successfully")
        else:
            self.logger.error(f"Request failed: {error_msg}")
        
        # Log total time elapsed
        if self.request_start_time:
            total_elapsed = time.time() - self.request_start_time
            self.logger.info(f"Total time elapsed: {total_elapsed:.2f}s")
    
    def log_result(self, result: Any, format_json: bool = True):
        """
        Log the cleaned/parsed result from LLM.
        
        Args:
            result: The result to log (usually a dict or JSON string)
            format_json: Whether to pretty-print JSON
        """
        self.logger.info("=== LLM Result ===")
        
        try:
            if isinstance(result, str):
                # Try to parse as JSON
                try:
                    result_dict = json.loads(result)
                    if format_json:
                        result_str = json.dumps(result_dict, indent=2, ensure_ascii=False)
                    else:
                        result_str = result
                except json.JSONDecodeError:
                    result_str = result
            elif isinstance(result, dict):
                if format_json:
                    result_str = json.dumps(result, indent=2, ensure_ascii=False)
                else:
                    result_str = str(result)
            else:
                result_str = str(result)
            
            # Log each line separately for better readability
            for line in result_str.split('\n'):
                self.logger.info(line)
                
        except Exception as e:
            self.logger.error(f"Error logging result: {e}")
            self.logger.info(f"Raw result: {result}")
        
        self.logger.info("=== End Result ===")
    
    def log_token_usage(self, usage: Dict[str, Any], provider: str = None):
        """
        Log token usage information.
        
        Args:
            usage: Dictionary containing token usage info
            provider: Optional provider name for context
        """
        self.logger.info("=== Token Usage ===")
        
        if provider:
            self.logger.info(f"Provider: {provider}")
        
        # Log standard token fields
        if "input_tokens" in usage:
            self.logger.info(f"Input tokens: {usage['input_tokens']}")
        elif "prompt_tokens" in usage:
            self.logger.info(f"Prompt tokens: {usage['prompt_tokens']}")
            
        if "output_tokens" in usage:
            self.logger.info(f"Output tokens: {usage['output_tokens']}")
        elif "completion_tokens" in usage:
            self.logger.info(f"Completion tokens: {usage['completion_tokens']}")
            
        if "total_tokens" in usage:
            self.logger.info(f"Total tokens: {usage['total_tokens']}")
        
        # Log any additional fields
        standard_fields = {"input_tokens", "output_tokens", "total_tokens", 
                          "prompt_tokens", "completion_tokens"}
        extra_fields = set(usage.keys()) - standard_fields
        for field in extra_fields:
            self.logger.info(f"{field}: {usage[field]}")
            
        self.logger.info("=== End Token Usage ===")
    
    def log_error(self, error: Exception, context: str = None):
        """
        Log an error with optional context.
        
        Args:
            error: The exception that occurred
            context: Optional context about where/why the error occurred
        """
        if context:
            self.logger.error(f"{context}: {str(error)}")
        else:
            self.logger.error(str(error))
        
        # Log the full traceback at debug level
        self.logger.debug("Full traceback:", exc_info=True)
    
    def log_info(self, message: str):
        """
        Log a general info message.
        
        Args:
            message: The message to log
        """
        self.logger.info(message)
    
    def log_debug(self, message: str):
        """
        Log a debug message.
        
        Args:
            message: The message to log
        """
        self.logger.debug(message)
    
    def log_warning(self, message: str):
        """
        Log a warning message.
        
        Args:
            message: The message to log
        """
        self.logger.warning(message)


# Global logger instance storage
_shared_loggers = {}


def get_logger(name: str, shared_name: str = None) -> LLMPipelineLogger:
    """
    Factory function to get a logger instance.
    
    Args:
        name: Name of the logger (usually the module name)
        shared_name: If provided, will return a shared logger instance with this name
        
    Returns:
        LLMPipelineLogger instance
    """
    if shared_name:
        # Return shared logger instance
        if shared_name not in _shared_loggers:
            _shared_loggers[shared_name] = LLMPipelineLogger(shared_name)
        return _shared_loggers[shared_name]
    else:
        # Return individual logger instance
        return LLMPipelineLogger(name)


def create_pipeline_logger(pipeline_name: str = "Memory_Pipeline") -> LLMPipelineLogger:
    """
    Create a shared logger instance for an entire pipeline run.
    
    Args:
        pipeline_name: Name for the pipeline log file
        
    Returns:
        LLMPipelineLogger instance that can be shared across steps
    """
    # Don't add timestamp to the logger name since LLMPipelineLogger will add it in the filename
    _shared_loggers[pipeline_name] = LLMPipelineLogger(pipeline_name)
    return _shared_loggers[pipeline_name]
