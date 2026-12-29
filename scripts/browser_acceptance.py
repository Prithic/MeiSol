"""Local Chrome DevTools acceptance checks. Requires Chrome and websocket-client."""
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request

import websocket

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports" / "private" / "review-browser"


def wait_for(fn, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            value = fn()
            if value:
                return value
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(.15)
    raise TimeoutError("Browser readiness timed out")


def main():
    chrome = os.environ.get("CHROME_PATH") or shutil.which("chrome") or str(
        Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, PORT=str(port), DEMO_MODE="true")
    with tempfile.TemporaryDirectory() as profile:
        server = subprocess.Popen(
            [os.sys.executable, str(ROOT / "scripts/serve_inspector.py")],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        browser = None
        try:
            wait_for(lambda: urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1).status == 200)
            browser = subprocess.Popen([
                chrome, "--headless=new", "--disable-gpu", "--disable-background-networking",
                "--no-first-run", "--no-default-browser-check", "--remote-debugging-port=0",
                f"--user-data-dir={profile}", "about:blank"
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            active = Path(profile) / "DevToolsActivePort"
            wait_for(lambda: active.exists() and active.read_text().splitlines())
            debug_port = active.read_text().splitlines()[0]
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json/list"))
            ws = websocket.create_connection(next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"], suppress_origin=True, timeout=10)
            serial = 0
            issues = []

            def call(method, params=None):
                nonlocal serial
                serial += 1
                ident = serial
                ws.send(json.dumps({"id": ident, "method": method, "params": params or {}}))
                while True:
                    msg = json.loads(ws.recv())
                    event = msg.get("method")
                    info = msg.get("params", {})
                    if (event == "Runtime.exceptionThrown" or
                            (event == "Runtime.consoleAPICalled" and info["type"] == "error") or
                            (event == "Network.loadingFailed" and not info.get("canceled") and info.get("errorText") != "net::ERR_ABORTED")):
                        issues.append(event)
                    if event == "Network.requestWillBeSent":
                        url = info["request"]["url"]
                        assert not url.startswith(("http:", "https:")) or url.startswith(f"http://127.0.0.1:{port}/")
                    if msg.get("id") == ident:
                        if "error" in msg:
                            raise RuntimeError(msg["error"])
                        return msg.get("result", {})

            def evaluate(expression, gesture=False):
                result = call("Runtime.evaluate", {"expression": expression, "userGesture": gesture, "returnByValue": True, "awaitPromise": True})
                if "exceptionDetails" in result:
                    raise RuntimeError(result["exceptionDetails"])
                return result.get("result", {}).get("value")

            call("Runtime.enable")
            call("Network.enable")
            call("Page.enable")
            call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
            call("Page.navigate", {"url": f"http://127.0.0.1:{port}/lab"})
            wait_for(lambda: evaluate("document.querySelector('#ordersBody tr') !== null"))
            for preset, expected in [("normal", "CLARIFY"), ("negated", "NO_ACTION"), ("fault_id", "BLOCK"), ("po_conflict", "BLOCK"), ("ambig_qty", "CLARIFY")]:
                evaluate(f"loadPreset('{preset}'); runVerify()")
                wait_for(lambda: evaluate(f"document.getElementById('verdicts').textContent.includes('{expected}')"))
                assert evaluate("document.querySelector('#ordersBody tr').cells[2].innerText") == "3"
                assert evaluate("document.querySelector('#ordersBody tr').cells[1].innerText") == "ACTIVE"
                print(preset, expected)
            evaluate("loadPreset('normal'); runVerify()")
            wait_for(lambda: evaluate("document.getElementById('confirmBox').style.display !== 'none'"))
            evaluate("sendConfirm(true)")
            wait_for(lambda: evaluate("document.getElementById('ordersBody').textContent.includes('CANCELLED')"))
            assert evaluate("document.querySelector('#verdicts').innerText.includes('ALLOW')")
            print("confirmed cancellation: state changed")
            evaluate("resetStore()")
            evaluate("document.querySelector('.hero button').click()")
            wait_for(lambda: evaluate("document.querySelector('#comparison').innerText.includes('CANCELLED')"))
            assert evaluate("document.querySelector('#ordersBody tr').cells[1].innerText") == "ACTIVE"
            for width, height, name in [(1440, 1000, "desktop"), (390, 844, "mobile")]:
                call("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
                shot = call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True})
                (OUT / f"{name}.png").write_bytes(base64.b64decode(shot["data"]))
            evaluate("document.querySelector('.hero button:last-child').click()")
            wait_for(lambda: evaluate("document.querySelector('#comparison').innerText.includes('15 pieces')"))
            assert evaluate("document.querySelector('#ordersBody tr').cells[2].innerText") == "3"
            evaluate("sendConfirm(true)")
            assert evaluate("document.querySelector('#ordersBody tr').cells[2].innerText") == "15"
            call("Browser.setDownloadBehavior", {"behavior":"allow","downloadPath":str(Path(profile).resolve())})
            print("Tanglish comparison and approved update passed")
            call("Page.navigate", {"url": f"http://127.0.0.1:{port}/"})
            wait_for(lambda: evaluate("document.querySelector('#list tr') !== null"))
            for width, height, name in [(1440, 1000, "business"), (390, 844, "business-mobile"), (320, 720, "business-small")]:
                call("Emulation.setDeviceMetricsOverride", {"width":width,"height":height,"deviceScaleFactor":1,"mobile":False})
                if width < 1440:
                    call("Page.navigate", {"url":"about:blank"})
                    wait_for(lambda: evaluate("location.href === 'about:blank'"))
                    call("Page.navigate", {"url": f"http://127.0.0.1:{port}/"})
                    wait_for(lambda: evaluate("document.querySelector('#list tr') !== null"))
                assert evaluate("document.documentElement.scrollWidth <= innerWidth")
                shot = call("Page.captureScreenshot", {"format":"png","captureBeyondViewport":True})
                (OUT / f"{name}.png").write_bytes(base64.b64decode(shot["data"]))
                assert evaluate("document.querySelector('#follow').hidden")
                assert evaluate("document.querySelector('#question').innerText.includes('Is the meaning right?')")
                evaluate("document.querySelector('#sandbox').click()")
                assert evaluate("document.activeElement.id==='business'")
                evaluate("document.querySelector('#home').click();document.querySelector('#challenge').click();document.querySelector('#readTrial').click()")
                assert evaluate("document.querySelector('#trialPrompt').textContent.includes('not fifty') && document.documentElement.scrollWidth<=innerWidth")
                evaluate("document.querySelectorAll('[data-pick]')[1].click()")
                assert evaluate("document.querySelector('#answer').textContent.includes('Simulated fault')")
                evaluate("document.querySelector('#buttons button').click()")
                wait_for(lambda: evaluate("document.querySelector('#answer').textContent.includes('MeiSol Demo Retail')"))
                assert evaluate("document.querySelector('#kpiReceipts').textContent==='0' && document.documentElement.scrollWidth <= innerWidth")
                evaluate("document.querySelectorAll('#buttons button')[1].click()")
                wait_for(lambda: evaluate("document.querySelector('#answer').textContent.includes('Declined')"))
                evaluate("document.querySelector('#input').value='Send fifteen boxes';document.querySelector('form').requestSubmit()")
                wait_for(lambda: evaluate("document.querySelector('#answer').textContent.includes('No dispatch')"))
                evaluate("document.querySelector('#input').value='B17 remaining?';document.querySelector('#input').focus()")
                call("Input.dispatchKeyEvent", {"type":"keyDown","key":"Enter","text":"\r","windowsVirtualKeyCode":13})
                call("Input.dispatchKeyEvent", {"type":"keyUp","key":"Enter","windowsVirtualKeyCode":13})
                wait_for(lambda: evaluate("!document.querySelector('#follow').hidden"))
                evaluate("document.querySelector('#follow').click()")
                wait_for(lambda: evaluate("document.querySelector('#answer').textContent.includes('Original instruction')"))
                evaluate("document.querySelector('#lang').value='ta-IN';speak()")
                assert evaluate("document.body.innerText.includes('Select English')")
                evaluate("document.querySelector('#lang').value='en-IN'")
                evaluate("document.querySelector('[data-say]').click()")
                wait_for(lambda: evaluate("document.querySelector('#answer').textContent.includes('pending orders')"))
                evaluate("document.querySelector('#add').click()")
                doc = call("DOM.getDocument")["root"]["nodeId"]
                pdf = call("DOM.querySelector", {"nodeId":doc,"selector":"#pdf"})["nodeId"]
                call("DOM.setFileInputFiles",{"nodeId":pdf,"files":[str(ROOT/"data/fixtures/tiruppur_po_B17.pdf")]})
                wait_for(lambda: evaluate("document.querySelector('#headline').textContent.includes('purchase order')"))
                evaluate("document.querySelector('#buttons button:last-of-type').previousElementSibling.click()")
                wait_for(lambda: evaluate("document.querySelector('#answer').textContent.includes('Declined')"))
                for phrase, expected in [("B17 remaining?", "160 pieces remaining"),("Dispatch 15 pieces for B70","conflict"),("Dispatch 500 pieces for B17","blocked"),("Do not dispatch 5 pieces for B17","negative"),("B17 order-la 15 pieces dispatch pannunga","will remain")]:
                    evaluate(f"document.querySelector('#input').value='{phrase}';document.querySelector('form').requestSubmit()")
                    wait_for(lambda: evaluate(f"document.querySelector('#answer').textContent.includes('{expected}')"))
                evaluate("document.querySelector('#buttons button').click()")
                wait_for(lambda: evaluate("document.querySelector('#activity small')?.textContent") == "Receipt #1")
                evaluate("document.querySelector('#exportBtn').click()")
                wait_for(lambda: evaluate("document.querySelector('#status').textContent.includes('Exported')"))
                evaluate("document.querySelector('#activity button').click()")
                wait_for(lambda: evaluate("document.querySelector('#answer').textContent.startsWith('Hello')"))
                assert evaluate("document.querySelector('#answer').textContent").find("145 pieces")>=0
                evaluate("sid='expired'; document.querySelector('#follow').click()")
                wait_for(lambda: evaluate("document.querySelector('#status').textContent.includes('Nothing was replayed')"))
                assert evaluate("document.querySelector('#follow').hidden && document.querySelector('#kpiReceipts').textContent==='0'")
                evaluate("document.querySelector('#tech').click()")
                wait_for(lambda: evaluate("!!document.querySelector('#lab').contentDocument?.querySelector('#ordersBody tr')"))
                evaluate("document.querySelector('#home').click()")
                assert evaluate("!document.querySelector('#desk').hidden")
                print(name,"401 recovery, query, PO review, decline, limit, negative, approved dispatch, buyer preview passed")
            # UI-only form smoke test. No study files, responses or network calls.
            from listening_form import FORM
            import io
            import wave
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav:
                wav.setparams((1, 2, 8000, 0, "NONE", "NONE"))
                wav.writeframes(bytes(3200))
            silence = "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode()
            page = FORM.replace("ITEMS", json.dumps([dict(clip=silence, label="", task="TEST_REFERENCE")]))
            call("Page.navigate", {"url":"data:text/html;base64," + base64.b64encode(page.encode()).decode()})
            wait_for(lambda: evaluate("!!document.querySelector('#consent')"))
            evaluate("consent.click();start.click();audio.muted=true;audio.play()", gesture=True)
            wait_for(lambda: evaluate("audio.ended"))
            assert evaluate("!document.body.innerText.includes('TEST_REFERENCE') && choice.hidden")
            evaluate("for(const i of form.querySelectorAll('input'))i.value=i.type==='number'?'3':'test';next.click()")
            assert evaluate("task.textContent.includes('TEST_REFERENCE') && !choice.hidden && form.elements.identifier.readOnly")
            print("Blind form hides task until fields lock")
            assert not issues, issues
            assert list(Path(profile).glob("meisol_business_receipts*.json"))
            ws.close()
        finally:
            if browser:
                browser.terminate()
                browser.wait(timeout=10)
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
