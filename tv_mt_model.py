"""Optional, pinned, resumable local translation model installation (CC BY-NC 4.0).
Weights stay in the local profile and are not shipped with SmartIPTV.
"""
import hashlib,json,os,time,threading
from pathlib import Path
REPO="JustFrederik/nllb-200-distilled-600M-ct2-int8"
REV="302d78f00e6fdb50a1064059df7c392b735e9d05"
NAME="facebook_nllb-200-distilled-600M"
FILES={"config.json":159,"model.bin":622595991,"shared_vocabulary.txt":2568098,"tokenizer.json":17331176,"tokenizer_config.json":564,"special_tokens_map.json":3548,"sentencepiece.bpe.model":4852054}
HASHES={"model.bin":"ed1beaf75134de7505315a5223162f56acff397eff6b50638a500d3936fe707b","tokenizer.json":"e316b82de11d0f951f370943b3c438311629547285129b0b81dadabd01bca665","sentencepiece.bpe.model":"14bb8dfb35c0ffdea7bc01e56cea38b9e3d5efcdcb9c251d6b40538e1aab555a"}
def location(user_data):return Path(user_data)/"mt_model_ct2"/NAME
def available(user_data):
    root=location(user_data)
    try:return all((root/n).stat().st_size==size for n,size in FILES.items())
    except OSError:return False
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def verified(p,n):
    return p.is_file() and p.stat().st_size==FILES[n] and (n not in HASHES or sha(p)==HASHES[n])
def install(user_data,notify=lambda n,t:None,cancelled=lambda:False):
    import requests
    dest=location(user_data);root=dest.parent;root.mkdir(parents=True,exist_ok=True)
    if available(user_data) and all(verified(dest/n,n) for n in FILES):
        notify(100,"Local model verified");return dest
    lock=root/"install-v160.lock"
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    os.close(fd)
    try:
        stage=root/("download-"+REV[:10]);stage.mkdir(exist_ok=True)
        total=sum(FILES.values());done=0
        with requests.Session() as session:
            for n,size in FILES.items():
                target=stage/n
                if verified(target,n):done+=size;continue
                part=target.with_suffix(target.suffix+".part")
                if part.exists() and part.stat().st_size>size:part.unlink()
                failures=0
                while (part.stat().st_size if part.exists() else 0)<size and failures<8:
                    if cancelled():raise InterruptedError("Cancelled; partial data retained")
                    offset=part.stat().st_size if part.exists() else 0
                    end=min(size-1,offset+4*1024*1024-1)
                    try:
                        headers={"Accept-Encoding":"identity","Range":f"bytes={offset}-{end}"}
                        with session.get(f"https://huggingface.co/{REPO}/resolve/{REV}/{n}?download=true&range={offset}-{end}",headers=headers,stream=True,timeout=(8,20)) as r:
                            r.raise_for_status()
                            if r.status_code==206:
                                if not r.headers.get("Content-Range","").startswith(f"bytes {offset}-"):raise OSError("Unexpected HTTP range")
                                mode="ab"
                            elif offset==0:mode="wb"
                            else:raise OSError("Server ignored resume range")
                            remain=end+1-offset
                            with part.open(mode) as f:
                                for block in r.iter_content(256*1024):
                                    if cancelled():raise InterruptedError("Cancelled; partial data retained")
                                    block=block[:remain];f.write(block);remain-=len(block)
                                    if remain<=0:break
                        current=part.stat().st_size
                        if current<=offset:raise OSError("No transfer progress")
                        failures=0
                        notify(int(96*(done+current)/total),f"Downloading {(done+current)//1048576}/{total//1048576} MB")
                    except InterruptedError:raise
                    except (requests.RequestException,OSError):
                        failures+=1
                        if failures>=8:raise
                        time.sleep(min(failures,3))
                if not verified(part,n):
                    if part.is_file() and part.stat().st_size==size:part.rename(part.with_suffix(part.suffix+".invalid-"+str(int(time.time()))))
                    raise OSError("Model file validation failed: "+n)
                part.replace(target);done+=size
        notify(97,"Validating translation model")
        from tokenizers import Tokenizer
        import ctranslate2
        tok=Tokenizer.from_file(str(stage/"tokenizer.json"))
        mt=ctranslate2.Translator(str(stage),device="cpu",compute_type="int8",intra_threads=2)
        tokens=["eng_Latn"]+tok.encode("The train is red.",add_special_tokens=False).tokens+["</s>"]
        out=mt.translate_batch([tokens],target_prefix=[["pes_Arab"]],beam_size=2,max_decoding_length=64)[0].hypotheses[0]
        if out and out[0]=="pes_Arab":out=out[1:]
        text=tok.decode([tok.token_to_id(x) for x in out],skip_special_tokens=True)
        if not any("\u0600"<=x<="\u06ff" for x in text):raise RuntimeError("Model inference validation failed")
        del mt,tok
        (stage/"origin.json").write_text(json.dumps({"repo":REPO,"revision":REV,"license":"CC-BY-NC-4.0","upstream":"facebook/nllb-200-distilled-600M","sha256":{n:sha(stage/n) for n in FILES}},indent=2),encoding="utf-8")
        if dest.exists():dest.rename(root/(dest.name+".old-"+str(int(time.time()))))
        stage.rename(dest);notify(100,"Local translation model installed");return dest
    finally:lock.unlink(missing_ok=True)
def model_panel(ui,user_data):
    from PyQt6.QtCore import QObject,pyqtSignal,QTimer
    from PyQt6.QtWidgets import QApplication,QWidget,QVBoxLayout,QLabel,QPushButton,QProgressBar,QMessageBox
    app=QApplication.instance()
    class Installer(QObject):
        progress=pyqtSignal(int,str);done=pyqtSignal(bool,str)
        def __init__(self):
            super().__init__(app)
            self.busy=False;self.cancel=threading.Event();self.value=0;self.message=""
            self.progress.connect(self.record);self.done.connect(self.finished)
        def record(self,n,t):self.value=n;self.message=t
        def finished(self,ok,t):self.busy=False;self.message=t
        def start(self):
            if self.busy:return
            self.busy=True;self.cancel.clear()
            def worker():
                try:install(user_data,self.progress.emit,self.cancel.is_set);self.done.emit(True,"Model ready / مدل آماده است")
                except Exception as exc:self.done.emit(False,"Model setup: "+str(exc))
            threading.Thread(target=worker,daemon=True,name="local-mt-install").start()
    if not hasattr(app,"_tv_mt_installer"):app._tv_mt_installer=Installer()
    owner=app._tv_mt_installer
    panel=QWidget();layout=QVBoxLayout(panel);layout.setContentsMargins(0,0,0,0)
    state=QLabel();state.setWordWrap(True);layout.addWidget(state)
    bar=QProgressBar();bar.setRange(0,100);layout.addWidget(bar)
    btn=QPushButton();btn.setIcon(ui.icon("download"));layout.addWidget(btn)
    def refresh():
        ready=available(user_data)
        state.setText(owner.message or ("Local model ready / مدل ترجمه محلی آماده است" if ready else "Local translation model not installed / مدل ترجمه محلی نصب نشده است"))
        btn.setText("Cancel / لغو دانلود" if owner.busy else ("Verify local model / بررسی مدل" if ready else "Install local translation / نصب مدل ترجمه"))
        bar.setVisible(owner.busy);bar.setValue(owner.value)
    def click():
        if owner.busy:owner.cancel.set();return
        if not available(user_data):
            if QMessageBox.question(panel,"Local translation model","Download approximately 650 MB of NLLB-200 distilled 600M INT8 model data.\nLicense: CC BY-NC 4.0 (noncommercial). Source: JustFrederik/nllb-200-distilled-600M-ct2-int8.\nSpeech stays local. Continue?")!=QMessageBox.StandardButton.Yes:return
        owner.start();refresh()
    btn.clicked.connect(click)
    timer=QTimer(panel);timer.setInterval(500);timer.timeout.connect(refresh);timer.start();refresh()
    return panel
