"""
RTSP Republisher - Forwards camera stream to MediaMTX
Uses FFmpeg to republish RTSP stream so MediaMTX can serve it to web
"""
import subprocess
import threading
import time
from typing import Optional


class RTSPRepublisher:
    """
    Republishes RTSP stream from camera to MediaMTX.
    This allows web dashboard to view the stream via MediaMTX WebRTC/HLS.
    """
    
    def __init__(
        self,
        source_url: str,
        target_url: str = "rtsp://mediamtx:8554/camera"
    ):
        self.source_url = source_url
        self.target_url = target_url
        self._process: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._restart_count = 0
        self._max_restarts = 10
        
    def start(self):
        """Start republishing in background thread"""
        if self._running:
            return
            
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        print(f"[Republisher] Started: {self.source_url} -> {self.target_url}")
        
    def stop(self):
        """Stop republishing"""
        self._running = False
        if self._process:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
        print("[Republisher] Stopped")
        
    def _run_loop(self):
        """Main loop - restart FFmpeg if it dies"""
        while self._running and self._restart_count < self._max_restarts:
            try:
                self._run_ffmpeg()
            except Exception as e:
                print(f"[Republisher] Error: {e}")
                
            if self._running:
                self._restart_count += 1
                print(f"[Republisher] Restarting ({self._restart_count}/{self._max_restarts})...")
                time.sleep(2)
                
    def _run_ffmpeg(self):
        """Run FFmpeg to republish stream"""
        cmd = [
            "ffmpeg",
            "-rtsp_transport", "tcp",
            "-i", self.source_url,
            "-c", "copy",  # No transcoding, just copy
            "-f", "rtsp",
            "-rtsp_transport", "tcp",
            self.target_url
        ]
        
        print(f"[Republisher] Running: {' '.join(cmd)}")
        
        self._process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Wait for process to finish (or be killed)
        self._process.wait()
        
        if self._process.returncode != 0:
            stderr = self._process.stderr.read().decode()
            print(f"[Republisher] FFmpeg exited with code {self._process.returncode}")
            if stderr:
                # Print last few lines of error
                lines = stderr.strip().split('\n')[-5:]
                for line in lines:
                    print(f"[Republisher] {line}")
