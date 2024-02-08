import subprocess
import os,sys,random,time


def get_mp3s_in_dir(path,nice_naming=False, return_subdirs=False):
    if not os.path.isdir(path):
        return []
    files=[]
    subdirs=[]
    for subdirpath,_,subdirfiles in os.walk(path):
        if not subdirpath==path:
            subdirs.append((subdirpath[len(path):] if nice_naming else subdirpath)+"/")
        for file in subdirfiles:
            if file.endswith(".mp3"):
                files.append(subdirpath+"/"+file)
                if nice_naming:
                    files[-1]=files[-1][len(path):-4]
                    if files[-1][0]=="/":
                        files[-1]=files[-1][1:]
    if return_subdirs:
        files+=subdirs
    return files

infolder="../../music/diegetic/to_trim"
outfolder="../../music/diegetic/"
offset="00:00:30"
duration="00:10:00"

for file_path in get_mp3s_in_dir(infolder):
	file_name=file_path.split("/")[-1].replace(" ","\ ")
	file_path=file_path.replace(" ","\ ")

	print("Trimming file {}".format(file_name))
	p=subprocess.Popen("ffmpeg -ss {} -t {} -i {} {}".format(offset,duration,file_path,outfolder+"/"+file_name),shell=True)                            
	p.wait()