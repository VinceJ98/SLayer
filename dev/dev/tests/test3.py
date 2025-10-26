import subprocess
entry="https://www.youtube.com/watch?v=3qQFKYNhhX4"
p=subprocess.Popen("yt-dlp --get-title " + entry,stdout=subprocess.PIPE, shell=True)
p.wait()
p.communicate()[0].strip().decode('ascii')