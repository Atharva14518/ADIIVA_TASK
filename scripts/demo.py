"""Build a captioned MP4 from responses from the running HTTP service."""
import json
import subprocess
import tempfile
import textwrap
import uuid
from pathlib import Path
from urllib.request import Request,urlopen
from PIL import Image,ImageDraw,ImageFont


def call(path,body=None):
    req=Request("http://127.0.0.1:7860"+path,data=json.dumps(body).encode() if body else None,
                headers={"Content-Type":"application/json"})
    with urlopen(req) as res:return json.load(res),dict(res.headers)


def run():
    result,_=call("/generate",{"topic":"Venus"})
    first=result['kept'][0]
    p=first['evidence']
    reader=uuid.uuid4().hex
    replies=[call("/facts?topic=Venus&age_band=9-12&reader_id="+reader) for _ in range(3)]
    load=json.loads(Path("artifacts/load.json").read_text())
    slides=[
        ("Generate","POST /generate",['Request   {"topic": "Venus"}',f"Response   {len(result['kept'])} kept, {len(result['rejected'])} rejected",first['text']]),
        ("Inspect the proof","GET /audit/"+first['id'],[call('/audit/'+first['id'])[0]['record']['text'],
         f"Time for one turn: {p['left']:.2f} Earth days",f"Time for one orbit: {p['right']:.2f} Earth days","Source: NASA-derived planetary fact sheet."]),
        ("Inspect a rejection","POST /generate", [result['rejected'][0]['text'],"Failed checks: "+', '.join(result['rejected'][0]['reasons'])]),
        ("Fetch for one reader","GET /facts", [f"Request {i+1}: "+ (r[0]['facts'][0]['text'] if r[0]['facts'] else "[]  (catalogue exhausted)") for i,r in enumerate(replies)]+["X-Catalogue-Tide: "+replies[0][1]['x-catalogue-tide']]),
        ("Read the experiment","Measured local HTTP workload",[f"{load['total']:,} requests, {load['errors']} errors",f"Server p99: {load['server_p99_ms']:.2f} ms", "Four warm topics, unique readers, one machine. Full results and model controls are in artifacts/."])
    ]
    with tempfile.TemporaryDirectory() as tmp:
        enc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','1','-i','-','-c:v','libx264','-r','24','-pix_fmt','yuv420p','-movflags','+faststart','artifacts/demo.mp4'],stdin=subprocess.PIPE)
        def font(n):
            for f in ['/System/Library/Fonts/Supplemental/Arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
                if Path(f).exists():return ImageFont.truetype(f,n)
            return ImageFont.load_default()
        for index,(title,endpoint,lines) in enumerate(slides):
            img=Image.new('RGB',(1280,720),'#101c2b')
            d=ImageDraw.Draw(img)
            d.text((72,55),'FACT ATLAS     /     LIVE API REPLAY',font=font(20),fill='#9be4ca')
            d.text((72,112),title,font=font(54),fill='white')
            d.text((74,202),endpoint,font=font(25),fill='#80ccec')
            y=285
            for line in lines:
                for part in textwrap.wrap(line,68):
                    d.text((74,y),part,font=font(29),fill='#e0e8ed')
                    y+=42
                y+=15
            d.rectangle((72,657,72+int(1136*(index+1)/len(slides)),662),fill='#9be4ca')
            for _ in range(8):enc.stdin.write(img.tobytes())
        enc.stdin.close()
        if enc.wait():raise RuntimeError("ffmpeg failed")


if __name__=='__main__':run()
