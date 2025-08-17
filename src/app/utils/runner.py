from loguru import logger 
import signal
import os
import time

# 对于长时间的流式传输，如果在进程结束的时候没有主动关闭会造成：
# 1. 关闭耗时非常久
# 2. 可能被强制杀死，导致数据错乱
# 所以需要对流式传输有优雅的处理

class GracefulRunner:
    """
    优雅的运行管理器 - 就像一个贴心的助手，会在合适的时机通知程序该继续还是停止
    """
    def __init__(self):
        self._keep_running = True
        self.original_sigint_handler = None
        self.original_sigterm_handler = None

    def __bool__(self):
        return self._keep_running
        
    def setup_signal_handlers(self):

        self.original_sigint_handler = signal.signal(signal.SIGINT, self._handle_signal)
        self.original_sigterm_handler = signal.signal(signal.SIGTERM, self._handle_signal)
        logger.info("🔧 信号处理器已设置")
        
    def _handle_signal(self, signum, frame):

        if not self._keep_running:
            return

        logger.info(f"🛑 收到信号 {signum}，标记停止运行...")
        self._keep_running = False

        # 避免抢占同一个文件描述符报错
        import random 
        time.sleep(random.random())
        
        # 然后调用原始的信号处理器，让uvicorn正常关闭
        if signum == signal.SIGINT and self.original_sigint_handler:
            logger.info("📤 转发SIGINT信号给uvicorn...")
            if callable(self.original_sigint_handler):
                self.original_sigint_handler(signum, frame)
            else:
                # 如果原始处理器是SIG_DFL，则执行默认行为
                signal.signal(signal.SIGINT, signal.SIG_DFL)
                os.kill(os.getpid(), signal.SIGINT)
        elif signum == signal.SIGTERM and self.original_sigterm_handler:
            logger.info("📤 转发SIGTERM信号给uvicorn...")
            if callable(self.original_sigterm_handler):
                self.original_sigterm_handler(signum, frame)
            else:
                signal.signal(signal.SIGTERM, signal.SIG_DFL)
                os.kill(os.getpid(), signal.SIGTERM)

runner = GracefulRunner()
