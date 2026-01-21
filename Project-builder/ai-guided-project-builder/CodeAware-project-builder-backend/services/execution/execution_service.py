import subprocess
import tempfile
import os
import sys
import time
import socket
import uuid
import signal
import logging
try:
    import psutil  # type: ignore
except ImportError:
    psutil = None  # type: ignore
from typing import Dict, Optional

# Configure logging
logger = logging.getLogger(__name__)

class ExecutionService:
    def __init__(self):
        # Store running Streamlit processes keyed by execution_id
        self.streamlit_processes = {}
        
    def execute_code(self, code: str, language: str) -> Dict:
        """Execute code in the specified language"""
        execution_id = str(uuid.uuid4())
        
        if language == "python":
            return self.execute_python(code, execution_id)
        elif language == "javascript":
            return self.execute_javascript(code, execution_id)
        elif language == "html":
            return self.render_html(code, execution_id)
        elif language == "css":
            return self.render_css(code, execution_id)
        else:
            raise ValueError(f"Unsupported language: {language}")
    
    def execute_python(self, code: str, execution_id: str) -> Dict:
        """Execute Python code and return the result"""
        with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as temp_file:
            temp_file.write(code.encode())
            temp_file_path = temp_file.name
        
        try:
            # Check if this is a Streamlit app
            is_streamlit = 'import streamlit' in code or 'from streamlit' in code
            
            if is_streamlit:
                # Terminate any existing process with the same execution_id
                self.terminate_streamlit_process(execution_id)
                
                # Execute Streamlit with a timeout
                # We can't capture the web output, but we can report if it started successfully
                try:
                    # Start Streamlit process on an available port
                    def _find_free_port(start_port: int = 8501, end_port: int = 8600) -> int:
                        for candidate in range(start_port, end_port + 1):
                            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                                try:
                                    s.bind(("127.0.0.1", candidate))
                                    return candidate
                                except OSError:
                                    continue
                        return 8501

                    port = _find_free_port()
                    
                    # Build the command with appropriate flags to run headless
                    streamlit_cmd = [
                        "streamlit", "run", 
                        temp_file_path,
                        "--server.address", "0.0.0.0",
                        "--server.port", str(port),
                        "--server.headless", "true",
                        "--server.runOnSave", "true",
                        "--browser.serverAddress", "0.0.0.0",
                        "--browser.gatherUsageStats", "false"
                        
                    ]
                    
                    # Use Popen instead of run so we don't block waiting for the process
                    # Cross-platform detached process
                    popen_kwargs = {
                        "stdout": subprocess.PIPE,
                        "stderr": subprocess.PIPE,
                        "text": True,
                    }
                    try:
                        # POSIX
                        process = subprocess.Popen(
                            streamlit_cmd,
                            start_new_session=True,
                            **popen_kwargs
                        )
                    except TypeError:
                        # Windows fallback
                        process = subprocess.Popen(
                            streamlit_cmd,
                            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                            **popen_kwargs
                        )
                    
                    # Store the process for later cleanup
                    self.streamlit_processes[execution_id] = process
                    
                    # Wait a short time to see if the process starts up without errors
                    time.sleep(2)
                    
                    # Check if the process is still running
                    if process.poll() is None:
                        # Still running, assume success
                        return {
                            "stdout": "Streamlit app is running successfully at http://localhost:" + str(port),
                            "stderr": "",
                            "exit_code": 0,
                            "execution_id": execution_id,
                            "is_streamlit": True,
                            "streamlit_url": f"http://localhost:{port}",
                            "streamlit_port": port
                        }
                    else:
                        # Process ended quickly, likely an error
                        stdout, stderr = process.communicate(timeout=1)
                        # Remove from tracked processes
                        if execution_id in self.streamlit_processes:
                            del self.streamlit_processes[execution_id]
                        return {
                            "stdout": stdout,
                            "stderr": stderr,
                            "exit_code": process.returncode,
                            "execution_id": execution_id,
                            "is_streamlit": True,
                            "streamlit_error": True
                        }
                
                except subprocess.TimeoutExpired:
                    # Cleanup if process tracking was started
                    if execution_id in self.streamlit_processes:
                        self.terminate_streamlit_process(execution_id)
                    return {
                        "stdout": "",
                        "stderr": "Timeout while starting Streamlit app",
                        "exit_code": -1,
                        "execution_id": execution_id,
                        "is_streamlit": True,
                        "streamlit_error": True
                    }
                except Exception as e:
                    # Cleanup if process tracking was started
                    if execution_id in self.streamlit_processes:
                        self.terminate_streamlit_process(execution_id)
                    return {
                        "stdout": "",
                        "stderr": f"Error running Streamlit app: {str(e)}",
                        "exit_code": -1,
                        "execution_id": execution_id,
                        "is_streamlit": True,
                        "streamlit_error": True
                    }
            else:
                # For regular Python, run normally
                result = subprocess.run(
                    [sys.executable, temp_file_path],
                    capture_output=True,
                    text=True,
                    timeout=10  # Set a timeout to prevent infinite loops
                )
                return {
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "exit_code": result.returncode,
                    "execution_id": execution_id,
                    "is_streamlit": False
                }
        except subprocess.TimeoutExpired:
            # Cleanup if process tracking was started for Streamlit
            if 'is_streamlit' in locals() and is_streamlit and execution_id in self.streamlit_processes:
                self.terminate_streamlit_process(execution_id)
            return {
                "stdout": "",
                "stderr": "Execution timed out",
                "exit_code": -1,
                "execution_id": execution_id,
                "is_streamlit": is_streamlit if 'is_streamlit' in locals() else False
            }
        finally:
            # Don't delete the file immediately as the Streamlit process might still be using it
            # We could implement a cleanup mechanism later
            if not 'is_streamlit' in locals() or not is_streamlit:
                os.unlink(temp_file_path)
    
    def execute_javascript(self, code: str, execution_id: str) -> Dict:
        """Execute JavaScript code using Node.js"""
        with tempfile.NamedTemporaryFile(suffix=".js", delete=False) as temp_file:
            temp_file.write(code.encode())
            temp_file_path = temp_file.name
        
        try:
            result = subprocess.run(
                ["node", temp_file_path],
                capture_output=True,
                text=True,
                timeout=10
            )
            return {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "exit_code": result.returncode,
                "execution_id": execution_id
            }
        except subprocess.TimeoutExpired:
            return {
                "stdout": "",
                "stderr": "Execution timed out",
                "exit_code": -1,
                "execution_id": execution_id
            }
        finally:
            os.unlink(temp_file_path)
    
    def render_html(self, html_code: str, execution_id: str) -> Dict:
        """Return HTML code for frontend to render"""
        return {
            "stdout": "",
            "stderr": "",
            "exit_code": 0,
            "execution_id": execution_id,
            "html_content": html_code
        }
    
    def render_css(self, css_code: str, execution_id: str) -> Dict:
        """Return CSS code for frontend to use with HTML"""
        return {
            "stdout": "",
            "stderr": "",
            "exit_code": 0,
            "execution_id": execution_id,
            "css_content": css_code
        }
    
    def render_website(self, html_code: str, css_code: str) -> Dict:
        """Combine HTML and CSS for rendering"""
        # Create a temporary HTML file with the CSS embedded
        temp_dir = tempfile.mkdtemp()
        html_file_path = os.path.join(temp_dir, "index.html")
        
        # Combine HTML and CSS
        full_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
            {css_code}
            </style>
        </head>
        <body>
        {html_code}
        </body>
        </html>
        """
        
        with open(html_file_path, "w") as html_file:
            html_file.write(full_html)
        
        # Return the combined HTML
        return {
            "rendered_html": full_html,
            "status": "success"
        }
    
    def terminate_streamlit_process(self, execution_id: str) -> bool:
        """Terminate a Streamlit process by execution_id"""
        if execution_id in self.streamlit_processes:
            process = self.streamlit_processes[execution_id]
            try:
                if process.poll() is None:
                    # Attempt graceful termination
                    try:
                        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                    except Exception:
                        # Windows or fallback: terminate children then process
                        try:
                            if psutil is not None:
                                proc = psutil.Process(process.pid)
                                for child in proc.children(recursive=True):
                                    try:
                                        child.terminate()
                                    except Exception:
                                        pass
                                try:
                                    proc.terminate()
                                except Exception:
                                    pass
                            else:
                                process.terminate()
                        except Exception:
                            process.terminate()

                    # Wait a bit for process to terminate, then force kill if needed
                    try:
                        process.wait(timeout=3)
                    except Exception:
                        try:
                            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                        except Exception:
                            try:
                                if psutil is not None:
                                    proc = psutil.Process(process.pid)
                                    for child in proc.children(recursive=True):
                                        try:
                                            child.kill()
                                        except Exception:
                                            pass
                                    try:
                                        proc.kill()
                                    except Exception:
                                        pass
                                else:
                                    process.kill()
                            except Exception:
                                process.kill()
            except Exception:
                pass

            # Remove from tracked processes
            del self.streamlit_processes[execution_id]
            return True
        return False 