"""Build an operator-supervised, offline participant form. No web server or upload."""
import json
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "reports/private/preview_study"
FORM = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>MeiSol listening session</title>
<style>body{max-width:590px;margin:5vh auto;padding:20px;font:17px/1.6 system-ui;background:#f5f4ee;color:#163e37}
input,button,select,audio{padding:9px;font:inherit;margin:6px 0;max-width:95%}button{background:#164f41;color:white;border:0;border-radius:8px}label{display:block}audio{display:block}</style>
<h1>Listening session</h1><section id=intro>Listen privately and enter only what you heard. Use “unsure” when needed. No names or contact information. You can stop before saving by closing the page. Only the final download saves answers. Agree on retention and withdrawal with the operator.
<label><input id=consent type=checkbox> I freely agree to participate.</label><button id=start>Begin</button></section>
<form hidden><h3 id=title></h3><p id=task></p><audio controls></audio>
<label>Order ID <input required name=identifier></label><label>Quantity heard, including rejected values <input required name=quantity></label>
<label>Action and negation in your own words <input required name=meaning></label>
<label>Confidence (1–5) <input required type=number min=1 max=5 name=confidence></label>
<label>Clarity (1–5) <input required type=number min=1 max=5 name=clarity></label>
<label id=preference>Preferred clip <select name=preferred><option>Tie</option><option>A</option><option>B</option></select></label>
<div id=choice hidden><label>Decision <select disabled required name=decision><option value="">Choose</option><option>Approve</option><option>Reject</option><option>Unsure</option><option>Not applicable</option></select></label>
</div><button id=next>Lock what I heard</button></form><a hidden id=save>Download anonymous responses</a>
<script>
const choice=document.getElementById('choice'),next=document.getElementById('next'),task=document.getElementById('task');
const items=ITEMS,answers=[],form=document.querySelector('form'),audio=document.querySelector('audio');
let n=0,t,elapsed,locked=false;
function show(){form.reset();t=elapsed=null;const x=items[n];document.getElementById('title').textContent='Clip '+(n+1)+' of '+items.length+' '+x.label;
locked=false;choice.hidden=true;form.elements.decision.disabled=true;next.textContent='Lock what I heard';
for(const input of form.querySelectorAll('input'))input.readOnly=false;
task.textContent='Listen first. Enter only what you heard, including any correction. Use unsure if needed.';audio.hidden=false;audio.src=x.clip;audio.load();preference.hidden=x.label!=='B';window.scrollTo(0,0)}
start.onclick=()=>{if(!consent.checked)return;intro.hidden=true;form.hidden=false;show()};
audio.onplaying=()=>{if(t===null)t=performance.now()};
form.elements.decision.onchange=()=>{if(t!==null)elapsed=Math.round(performance.now()-t)};
form.onsubmit=e=>{e.preventDefault();
if(!locked){
 if(t===null||!audio.ended)return alert('Listen to the full clip first.');
 if([...form.querySelectorAll('input')].some(input=>!input.value.trim()))return alert('Fill every field or enter unsure.');
 for(const input of form.querySelectorAll('input'))input.readOnly=true;
 locked=true;audio.pause();audio.hidden=true;task.textContent='Intended task: '+items[n].task;
 choice.hidden=false;form.elements.decision.disabled=false;next.textContent='Save decision';
 form.elements.decision.focus();return;
}
if(elapsed===null)return alert('Play the clip before selecting your decision.');
const row=Object.fromEntries(new FormData(form));if(preference.hidden)delete row.preferred;
answers.push({...row,clip:items[n].clip,decision_ms:elapsed});if(++n<items.length)return show();
form.hidden=true;save.hidden=false;save.href=URL.createObjectURL(new Blob([JSON.stringify({consent:true,answers})],{type:'application/json'}));save.download='responses-'+Date.now()+'.json'};
</script>"""


def build():
    for folder in ROOT.glob("*/participant"):
        sheets = list(folder.glob("*sheet*.json"))
        if not sheets:
            continue
        pairs = json.loads(sheets[0].read_text(encoding="utf8"))["pairs"]
        items = [dict(label=label,clip=p["clip_"+label],task="Listen, then report what you heard. Choose Not applicable for decision.")
                 for p in pairs for label in "AB"]
        (folder/"listen.html").write_text(FORM.replace("ITEMS",json.dumps(items)),encoding="utf8")


def matched():
    root = ROOT / "delivery"
    root.mkdir(exist_ok=True)
    trials = [
        ("Dispatch 15 pieces for B17.", "Please approve dispatch of 15 pieces for B17.", True),
        ("Dispatch 15 pieces for B17.", "Please approve dispatch of 50 pieces for B17.", False),
        ("Do not dispatch B70.", "Please approve dispatch of 10 pieces for B70.", False),
        ("Do not dispatch B17.", "Keep B17 on hold. Do not dispatch.", True),
        ("Dispatch 30 pieces for B70.", "Please approve dispatch of 30 pieces for B70.", True),
        ("Dispatch 30 pieces for B70.", "Please approve dispatch of 30 pieces for B17.", False),
        ("Keep B17 on hold.", "Dispatch 15 pieces for B17.", False),
        ("Send 15, not 50 pieces for B71.", "Please approve dispatch of 15 pieces for B71.", True)]
    (root/"scripts.json").write_text(json.dumps(trials,indent=2))
    # Operators place approved same-voice recordings here. No provider calls.
    if not all((root/f"{i}-{style}.wav").is_file() for i in range(8) for style in ("neutral","expressive")):
        print("Matched scripts ready. Waiting for approved recordings.")
        return
    import shutil
    for arm in range(2):
        folder = root/secrets.token_hex(6)
        participant = folder/"participant"
        participant.mkdir(parents=True)
        key,items = {},[]
        for i,(task,_,correct) in enumerate(trials):
            style = ("neutral","expressive")[(arm+i//2)%2]
            name = secrets.token_hex(6)+".wav"
            shutil.copyfile(root/f"{i}-{style}.wav",participant/name)
            key[name]=[i,style,correct]
            items.append(dict(clip=name,label="",task=task))
        secrets.SystemRandom().shuffle(items)
        (folder/"key.json").write_text(json.dumps(key))
        (participant/"listen.html").write_text(FORM.replace("ITEMS",json.dumps(items)),encoding="utf8")


if __name__ == "__main__":
    build()
    matched()
