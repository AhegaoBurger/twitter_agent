from apscheduler.schedulers.blocking import BlockingScheduler
from bot import CecilDAOBot
from config import CYCLE_INTERVAL_MINUTES

def main_job():
    """The function that the scheduler will run."""
    print("Starting new cycle...")
    bot = CecilDAOBot()
    bot.execute_cycle()
    print("Cycle finished.")

if __name__ == '__main__':
    scheduler = BlockingScheduler()
    # Schedule main_job to run every X minutes
    scheduler.add_job(main_job, 'interval', minutes=CYCLE_INTERVAL_MINUTES)
    print("Scheduler started. First cycle will run immediately.")
    scheduler.start() # This starts the blocking scheduler
