import logging
from pathlib import Path

LOG_FILE = Path(__file__).resolve().parent.parent / "logs" / "log.txt"

logging.basicConfig(
                    handlers=[
                    logging.FileHandler(LOG_FILE),
                    logging.StreamHandler()
                    ],
                    format='%(asctime)s:%(msecs)d %(name)s %(levelname)s %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S',
                    level=logging.DEBUG)

logger = logging.getLogger('azaanLogger')
