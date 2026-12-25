-- Run daily (cron / cloud scheduler) against DATABASE_URL.
delete from replay_jti where expires_at < now() - interval '1 day';
