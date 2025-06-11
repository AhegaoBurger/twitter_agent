Setup Guide
1. docker compose up (it will create the image)
2. if you want to rebuild the image (maybe you changed the code), do `docker compose build --no-cache`, remember to delete old images and reclaim the space on your drive
3. in another terminal do `docker compose exec posting-app bash`, this will give you access to the terminal inside docker from which you can start the agent script
4. remember to make sure browser use has all the necessary browser sessions configured before hand, either by copying them from the local filesystem or manually logging in through vnc (remeber to pass the `google-chrome --user-data-dir=/home/appuser/.config/browseruse/default` argument to log in to correct profile).
5. You can now start the script with `uv run main.py`
