from playsound import playsound


import threading
songs=["goodToYou.m4a","rain.wav"]

for i in range(2):
	print(i)
	t = threading.Thread(target=playsound, args=(songs[i],))
	print(i)
	t.start()