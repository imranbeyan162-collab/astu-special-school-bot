# Render starts the site with `gunicorn app:app`, which reads this file by itself.
#
# Answers from the AI take a second or two. With threads, up to 16 visitors can
# be served at the same moment instead of waiting in line behind each other.
workers = 1
threads = 16
timeout = 60
