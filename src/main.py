# src/main.py
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from bot import CecilDAOBot
from config import CYCLE_INTERVAL_MINUTES
import time
import traceback
import threading
import logging
import sys

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

# Set specific loggers to appropriate levels
logging.getLogger('telegram').setLevel(logging.WARNING)
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('apscheduler').setLevel(logging.INFO)

# Global lock to prevent job overlap
job_running = threading.Lock()


def main_job():
    """The function that the scheduler will run."""
    # Try to acquire the lock with a timeout
    if not job_running.acquire(blocking=False):
        print("Previous job still running, skipping this execution.")
        return

    try:
        print("\n" + "="*50)
        print("Starting new cycle...")
        print("="*50)
        start_time = time.time()

        bot = CecilDAOBot()
        bot.execute_cycle()

        elapsed_time = time.time() - start_time
        print(f"\n{'='*50}")
        print(f"Cycle finished in {elapsed_time:.2f} seconds.")
        print(f"{'='*50}\n")

    except Exception as e:
        print(f"Error in main job: {e}")
        traceback.print_exc()
    finally:
        # Always release the lock
        job_running.release()


if __name__ == "__main__":
    # Configure scheduler with limited thread pool
    jobstores = {"default": MemoryJobStore()}
    executors = {
        "default": ThreadPoolExecutor(max_workers=1)  # Only allow 1 job at a time
    }
    job_defaults = {
        "coalesce": True,  # Combine multiple pending executions into one
        "max_instances": 1,  # Never run more than 1 instance of the job
        "misfire_grace_time": 30,  # Allow 30 seconds of delay before considering a job missed
    }

    scheduler = BlockingScheduler(
        jobstores=jobstores, executors=executors, job_defaults=job_defaults
    )

    # Schedule main_job to run every X minutes
    scheduler.add_job(
        main_job,
        "interval",
        minutes=CYCLE_INTERVAL_MINUTES,
        id="main_job",
        replace_existing=True,
    )

    print(f"Scheduler started. Running every {CYCLE_INTERVAL_MINUTES} minutes.")
    print("First cycle will run immediately.")
    print("-" * 50)

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\nScheduler stopped by user.")
        scheduler.shutdown()
