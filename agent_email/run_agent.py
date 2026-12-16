from agent import AgentForEmail
from config import settings
from auth_dest_email_utils import ensure_auth_destination_emails_csv
import time, os

from log_utils import init_logging, logger, perf_timer

def main():
    # Initialize Loguru-based logging
    init_logging(
        app_name="agent_email",
        level=getattr(settings, "LOG_LEVEL", "INFO"),
    )

    # Initialize the agent (which internally initializes AuthEmailUtils)
    agent = AgentForEmail()
    if not ensure_auth_destination_emails_csv(file_path=os.path.join(os.path.dirname(__file__), 'auth_destination_emails.csv')):
        logger.info('No auth csv found')

    logger.info('Starting AgentForEmail poller...')
    while True:
        try:
            with perf_timer("poll_cycle"):
                results = agent.process_unread_emails(max_messages=10)
                for r in results:
                    with perf_timer("process_message"):
                        logger.info('Processed message: {}', r.model_dump())
        except Exception as e:
            logger.exception('Poller error: {}', e)
        time.sleep(int(getattr(settings, 'POLL_INTERVAL_SECONDS', 30) or 30))

if __name__ == '__main__':
    main()
