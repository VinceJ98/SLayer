import pyaudio

p = pyaudio.PyAudio()

print([p.get_device_info_by_host_api_device_index(0, i).get('name') for i in range(p.get_host_api_info_by_index(0).get("deviceCount")) if p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0])

teste={1:"hey",2:"bla"}
print(list(teste.keys()))