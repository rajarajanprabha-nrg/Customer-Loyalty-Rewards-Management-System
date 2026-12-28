from pathlib import Path
from playwright.sync_api import sync_playwright
import re, time, os
P=Path(__file__).resolve().parent/'output/screenshots';P.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1450,'height':980},device_scale_factor=1)
    page.goto(os.getenv('STREAMLIT_URL','http://127.0.0.1:8501'),wait_until='domcontentloaded')
    page.get_by_role('heading',name='Loyalty overview').wait_for(timeout=90000)
    for name in ([] if __import__('os').getenv('ADMIN_ONLY') else ['Dashboard','Members','Tiers','Points Ledger','Rewards Catalog','Redemptions','Offers','Segments','Recommendations','Analytics','Reports']):
        page.get_by_text(name,exact=True).first.click()
        page.wait_for_timeout(2000)
        if name=='Reports':
            page.get_by_role('button',name='Generate draft').click()
            page.get_by_text('Generation mode:',exact=False).wait_for(timeout=90000)
        page.wait_for_timeout(1000)
        errors=page.locator('[data-testid="stException"]').count()
        if errors: print('ERROR',name,page.locator('[data-testid="stException"]').inner_text());raise RuntimeError(name)
        page.screenshot(path=str(P/(name.lower().replace(' ','_')+'.png')),full_page=False)
        print('Captured',name,flush=True)
    page.get_by_role('combobox').first.click()
    page.get_by_role('option',name='Admin',exact=True).click()
    page.wait_for_timeout(1500)
    page.get_by_text('Admin',exact=True).last.click()
    page.get_by_role('heading',name='Program configuration & live simulator').wait_for(timeout=60000)
    page.screenshot(path=str(P/'admin.png'));print('Captured Admin',flush=True)
    page.get_by_role('button',name='Simulate purchase').click()
    page.get_by_text('Generation mode:',exact=False).wait_for(timeout=90000)
    page.get_by_text('Generation mode:',exact=False).scroll_into_view_if_needed()
    page.screenshot(path=str(P/'live_simulator.png'));print('Captured live simulator',flush=True)
    browser.close()
