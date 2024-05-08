import numpy as np


def bezier(x):
    #return 6*x**5 -15*x**4 + 10*x**3   # 5th degree polynomial spline
    return (np.exp(x)-1)/(np.exp(1)-1) # exponential
    #return x * x * (3.0 - 2.0 * x)     # cubic bezier

def read_mp3(path, create_lp=True,max_minutes=10, rand_strt_pt=False, equalize=True, normalize=False):
    # passing strt_pt=-1 will generate a random starting point
    def _read_file(path,max_minutes,strt_pt=0):
        """MP3 to numpy array"""
        a_res = pydub.AudioSegment.from_mp3(path)

        # this is in ms!, only use for a
        max_pts=max_minutes*60*1000
        if len(a_res)>max_pts:
            if strt_pt==-1:
                strt_pt=np.random.randint(0,len(a_res)-max_pts)
            a_res=a_res[strt_pt:strt_pt+max_pts]

        y_res = np.array(a_res.get_array_of_samples())
        return a_res,y_res,strt_pt

    a,y,strt_pt=_read_file(path,max_minutes,-1 if rand_strt_pt else 0)
    if create_lp:
        lp_path="../music/_fx/"+"_".join(path.split("/")[2:])
        if not os.path.isfile(lp_path):
            p=subprocess.Popen("sox \"{}\" \"{}\" lowpass 1000".format(path,lp_path),shell=True)
            print("Generating FX-Version...")
            p.wait()
            print("FX-Version generated!")
        _,y_lp,_=_read_file(lp_path,max_minutes,strt_pt)
    else:
        y_lp = None
    if a.channels == 2:
        y = y.reshape((-1, 2))
        if create_lp:
            y_lp = y_lp.reshape((-1, 2))

    if equalize:
        y=(np.float32(y)*2500/(np.float32(y).std())).astype(np.int16)
        if create_lp:
            y_lp=(np.float32(y_lp)*2500/(np.float32(y).std())).astype(np.int16)

    if normalize:
        y=np.float32(y) / 2**15
        if create_lp:
            y_lp=np.float32(y_lp) / 2**15



    return y, y_lp,{"rate":a.frame_rate,"sample_width":a.sample_width,"channels":a.channels}
