"""Render actual Mesh Scout popup HTML + CSS without loading extension JS."""
from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parent.parent
html=(base/'extension/popup.html').read_text()
css=(base/'extension/popup.css').read_text()
html=html.replace('<link rel="stylesheet" href="popup.css">',f'<style>{css}</style>')
html=html.replace('<script src="detector.js"></script>','').replace('<script src="popup.js"></script>','')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':470,'height':1000},device_scale_factor=1.4)
    page.set_content(html)
    page.evaluate("""() => {
        document.querySelector('#domain').textContent='demo.meshscout.local';
        const b=document.querySelector('#capture-status');b.textContent='RECORDING';b.classList.add('on');
        document.querySelector('#dot').classList.add('on');
        document.querySelector('#gpu').disabled=false;
        document.querySelector('#candidates-wrap').hidden=true;
        document.querySelector('#gpu-summary').textContent='🟢 mesh-scout-gpu-demo.glb · 1 меш · 12 треугольников';
        document.querySelector('#gpu-summary').dataset.status='saved';
        document.querySelector('#models-num').textContent='4';
        document.querySelector('#resources-num').textContent='7';
        document.querySelector('#format-num').textContent='29';
        document.querySelector('#items').innerHTML = `
          <article class="asset"><div class="file-icon">GLB</div><div class="asset-info"><div class="asset-name">scene_robot.glb</div><div class="asset-meta">demo.meshscout.local · 2.4 MB · NETWORK</div><div class="asset-actions"><button class="mini-button primary">⇩ Скачать</button><button class="mini-button ghost">⧉ URL</button></div></div></article>
          <article class="asset"><div class="file-icon">GLTF</div><div class="asset-info"><div class="asset-name">robot_materials.gltf</div><div class="asset-meta">demo.meshscout.local · 318 KB · NETWORK</div><div class="asset-actions"><button class="mini-button primary">⇩ Скачать</button><button class="mini-button">▣ ZIP + файлы</button></div></div></article>`;
        document.querySelector('#download-all').disabled=false;
        document.querySelector('#download-all').textContent='⇩ Скачать все модели (4 из 4)';
    }""")
    page.screenshot(path=str(base/'preview.png'),full_page=True)
    print('Rendered',base/'preview.png')
    browser.close()
