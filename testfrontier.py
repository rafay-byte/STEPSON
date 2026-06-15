import time
import pandas as pd
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class FrontiersEditorScraper:
    def __init__(self, headless=True):
        self.driver = None
        self.members_data = []
        self.headless = headless
        self.setup_driver()

    def setup_driver(self):
        chrome_options = Options()

        # Speed boost: disable media and UI features
        prefs = {
            "profile.managed_default_content_settings.images": 2,
            "profile.managed_default_content_settings.stylesheets": 2,
            "profile.managed_default_content_settings.plugins": 2
        }
        chrome_options.add_experimental_option("prefs", prefs)

        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument(
            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        if self.headless:
            chrome_options.add_argument('--headless')

        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.set_page_load_timeout(20)
        self.driver.implicitly_wait(3)
        logger.info("Chrome WebDriver initialized")

    def accept_cookies(self):
        try:
            buttons = [
                "//button[contains(text(), 'Accept')]",
                "//button[contains(text(), 'OK')]",
                "//button[contains(text(), 'Agree')]",
            ]
            for selector in buttons:
                try:
                    btn = WebDriverWait(self.driver, 3).until(EC.element_to_be_clickable((By.XPATH, selector)))
                    btn.click()
                    time.sleep(1)
                    return
                except: continue
        except: pass

    def get_all_member_cards(self, url):
        self.driver.get(url)
        time.sleep(3)
        self.accept_cookies()
        self.scroll_to_load_all()

        selectors = [
            "//div[contains(@class, 'editor-card')]",
            "//a[contains(@href, '/people/')]"
        ]
        cards = []
        for sel in selectors:
            try:
                found = self.driver.find_elements(By.XPATH, sel)
                if found:
                    cards.extend(found)
                    break
            except: continue

        unique_links = list({c.get_attribute('href') for c in cards if c.get_attribute('href')})
        logger.info(f"Found {len(unique_links)} unique profile links")
        return unique_links

    def scroll_to_load_all(self):
        prev_height = self.driver.execute_script("return document.body.scrollHeight")
        for _ in range(10):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == prev_height:
                break
            prev_height = new_height
        logger.info("Scrolling complete")

    def extract_member_info(self, url):
        try:
            self.driver.get(url)
            time.sleep(2)

            name = self.extract_name()
            affiliation = self.extract_affiliation()

            if name:
                return {
                    'name': name,
                    'affiliation': affiliation if affiliation else 'Not found',
                    'url': url
                }
        except Exception as e:
            logger.warning(f"Error processing {url}: {e}")
        return None

    def extract_name(self):
        selectors = [
            "//h1", "//div[contains(@class,'name')]//h1",
            "//div[contains(@class,'profile')]//h1"
        ]
        for sel in selectors:
            try:
                name = self.driver.find_element(By.XPATH, sel).text.strip()
                if name:
                    return name
            except: continue
        return None

    def extract_affiliation(self):
        selectors = [
            "//div[contains(@class, 'affiliation')]",
            "//div[contains(text(), 'University') or contains(text(), 'College')]",
            "//span[contains(@class, 'affiliation')]"
        ]
        for sel in selectors:
            try:
                el = self.driver.find_element(By.XPATH, sel)
                if el and len(el.text.strip()) > 5:
                    return el.text.strip()
            except: continue
        return None

    def scrape_all_members(self, url, max_members=None):
        profile_links = self.get_all_member_cards(url)

        for i, link in enumerate(profile_links, 1):
            if max_members and i > max_members:
                break

            logger.info(f"[{i}/{len(profile_links)}] Scraping: {link}")
            info = self.extract_member_info(link)
            if info:
                self.members_data.append(info)
                logger.info(f"✓ {info['name']}")
            else:
                logger.warning(f"✗ Failed to scrape {link}")
            time.sleep(1)

    def save_to_excel(self, filename='scraped_editors.xlsx'):
        if not self.members_data:
            logger.warning("No data to save")
            return
        df = pd.DataFrame(self.members_data).drop_duplicates(subset=['name'])
        df['Has Affiliation'] = df['affiliation'].apply(lambda x: 'Yes' if x != 'Not found' else 'No')
        df = df[['name', 'affiliation', 'Has Affiliation', 'url']]
        df.columns = ['Name', 'Affiliation', 'Has Affiliation', 'Profile URL']
        df.to_excel(filename, index=False)
        logger.info(f"Saved {len(df)} records to {filename}")
        return df

    def close(self):
        if self.driver:
            self.driver.quit()

# ============================
# Main Function
# ============================

def main():
    url = "https://www.frontiersin.org/journals/behavioral-economics/editors"
    scraper = FrontiersEditorScraper(headless=True)
    try:
        start = time.time()
        scraper.scrape_all_members(url, max_members=30)  # Set limit for testing or remove for full scrape
        scraper.save_to_excel('frontiers_behavioral_editors_fast.xlsx')
        logger.info(f"✅ Scraping complete in {(time.time() - start):.2f} seconds")
    finally:
        scraper.close()
        logger.info("Browser closed")

if __name__ == "__main__":
    main()
