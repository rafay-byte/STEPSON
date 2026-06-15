import time
import pandas as pd
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from selenium.webdriver.common.action_chains import ActionChains
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class FrontiersEditorScraper:
    def __init__(self, headless=True):
        self.driver = None
        self.members_data = []
        self.headless = headless
        self.setup_driver()

    def setup_driver(self):
        """Setup Chrome WebDriver with optimized options"""
        chrome_options = Options()

        # Performance optimizations
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-popup-blocking')
        chrome_options.add_argument('--disable-notifications')
        chrome_options.add_argument('--enable-automation')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.page_load_strategy = 'normal'

        # User agent to appear more like a regular browser
        chrome_options.add_argument(
            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

        if self.headless:
            chrome_options.add_argument('--headless')

        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.set_page_load_timeout(30)
            self.driver.implicitly_wait(5)
            logger.info("Chrome WebDriver initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Chrome WebDriver: {e}")
            raise

    def accept_cookies(self):
        """Accept cookies if banner appears"""
        try:
            # Wait for cookie banner and click accept
            cookie_selectors = [
                "button[id*='accept']",
                "button[class*='accept']",
                "button[data-testid*='accept']",
                "//button[contains(text(), 'Accept')]",
                "//button[contains(text(), 'OK')]",
                "//button[contains(text(), 'Agree')]",
                "//button[contains(text(), 'Allow')]"
            ]

            for selector in cookie_selectors:
                try:
                    if selector.startswith("//"):
                        element = WebDriverWait(self.driver, 3).until(
                            EC.element_to_be_clickable((By.XPATH, selector))
                        )
                    else:
                        element = WebDriverWait(self.driver, 3).until(
                            EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                        )
                    element.click()
                    logger.info("Cookies accepted")
                    time.sleep(2)
                    return True
                except:
                    continue
        except Exception as e:
            logger.debug(f"No cookie banner found or error accepting cookies: {e}")
        return False

    def get_all_member_cards(self, url):
        """Get all member cards from the main page"""
        try:
            logger.info(f"Loading main page: {url}")
            self.driver.get(url)
            time.sleep(5)  # Give page time to load

            # Accept cookies
            self.accept_cookies()

            # Scroll to load all content
            self.scroll_to_load_all()

            # Find all member cards
            member_cards = []

            # Try different selectors for member cards
            card_selectors = [
                "//div[contains(@class, 'editor-card')]",
                "//div[contains(@class, 'member-card')]",
                "//article[contains(@class, 'editor')]",
                "//div[@class='card' or contains(@class, 'person-card')]",
                "//a[contains(@href, '/people/')]",
                "//div[contains(@class, 'person')]//a",
                "//div[contains(@class, 'editorial-board')]//a[contains(@href, '/people/')]",
                "//div[contains(@class, 'editor')]//a[contains(@href, '/people/')]"
            ]

            for selector in card_selectors:
                try:
                    cards = self.driver.find_elements(By.XPATH, selector)
                    if cards:
                        logger.info(f"Found {len(cards)} cards with selector: {selector}")
                        member_cards.extend(cards)
                        break
                except Exception as e:
                    logger.debug(f"Selector {selector} failed: {e}")
                    continue

            # Remove duplicates and filter valid cards
            unique_cards = []
            seen_hrefs = set()

            for card in member_cards:
                try:
                    href = card.get_attribute('href')
                    if href and '/people/' in href and href not in seen_hrefs:
                        seen_hrefs.add(href)
                        unique_cards.append(card)
                    elif not href and card.find_elements(By.XPATH, ".//a[contains(@href, '/people/')]"):
                        # If card itself doesn't have href, look for link inside
                        inner_link = card.find_element(By.XPATH, ".//a[contains(@href, '/people/')]")
                        href = inner_link.get_attribute('href')
                        if href and href not in seen_hrefs:
                            seen_hrefs.add(href)
                            unique_cards.append(inner_link)
                except Exception as e:
                    logger.debug(f"Error processing card: {e}")
                    continue

            logger.info(f"Found {len(unique_cards)} unique member cards")
            return unique_cards

        except Exception as e:
            logger.error(f"Error getting member cards: {e}")
            return []

    def scroll_to_load_all(self):
        """Scroll to load all content on the page"""
        try:
            last_height = self.driver.execute_script("return document.body.scrollHeight")
            scroll_attempts = 0
            max_attempts = 15

            while scroll_attempts < max_attempts:
                # Scroll down smoothly
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(3)

                # Try to click "Load More" buttons if they exist
                try:
                    load_more_buttons = self.driver.find_elements(By.XPATH,
                        "//button[contains(text(), 'Load More') or contains(text(), 'Show More') or contains(text(), 'View More')]")
                    for button in load_more_buttons:
                        if button.is_displayed() and button.is_enabled():
                            self.driver.execute_script("arguments[0].click();", button)
                            time.sleep(3)
                            break
                except:
                    pass

                # Check if new content loaded
                new_height = self.driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    break

                last_height = new_height
                scroll_attempts += 1

            logger.info(f"Completed scrolling after {scroll_attempts} attempts")

        except Exception as e:
            logger.error(f"Error during scrolling: {e}")

    def extract_member_info(self, card):
        """Extract member information by clicking on card and navigating to bio"""
        try:
            # Get the member URL
            if card.tag_name == 'a':
                member_url = card.get_attribute('href')
            else:
                link = card.find_element(By.XPATH, ".//a[contains(@href, '/people/')]")
                member_url = link.get_attribute('href')

            if not member_url:
                return None

            logger.info(f"Processing member: {member_url}")

            # Open member page in new tab
            self.driver.execute_script("window.open(arguments[0]);", member_url)
            self.driver.switch_to.window(self.driver.window_handles[-1])

            time.sleep(4)  # Give page time to load

            # Extract name from the page
            name = self.extract_member_name()

            # Extract affiliation
            affiliation = self.extract_affiliation()

            # Close current tab and switch back to main window
            self.driver.close()
            self.driver.switch_to.window(self.driver.window_handles[0])

            if name:
                return {
                    'name': name,
                    'affiliation': affiliation if affiliation else 'Not found',
                    'url': member_url
                }

        except Exception as e:
            logger.error(f"Error extracting member info: {e}")
            # Make sure to close any extra tabs and return to main window
            try:
                if len(self.driver.window_handles) > 1:
                    self.driver.close()
                    self.driver.switch_to.window(self.driver.window_handles[0])
            except:
                pass

        return None

    def extract_member_name(self):
        """Extract member name from profile page"""
        try:
            name_selectors = [
                "//h1[contains(@class, 'name')]",
                "//h1",
                "//h2[contains(@class, 'name')]",
                "//div[contains(@class, 'name')]//h1",
                "//div[contains(@class, 'profile')]//h1",
                "//span[contains(@class, 'name')]",
                "//div[contains(@class, 'person-name')]",
                "//div[contains(@class, 'author-name')]"
            ]

            for selector in name_selectors:
                try:
                    name_element = self.driver.find_element(By.XPATH, selector)
                    name = name_element.text.strip()
                    if name and len(name) > 2 and not any(x in name.lower() for x in ['editor', 'profile', 'bio']):
                        logger.info(f"Found name: {name}")
                        return name
                except:
                    continue

        except Exception as e:
            logger.error(f"Error extracting name: {e}")

        return None

    def extract_affiliation(self):
        """Extract affiliation from bio section"""
        try:
            # Try to click Bio tab first
            bio_tab_selectors = [
                "//button[contains(text(), 'Bio')]",
                "//a[contains(text(), 'Bio')]",
                "//tab[contains(text(), 'Bio')]",
                "//div[contains(@class, 'tab') and contains(text(), 'Bio')]",
                "//button[@aria-label='Bio' or @title='Bio']",
                "//li[contains(@class, 'tab') and contains(text(), 'Bio')]"
            ]

            bio_clicked = False
            for selector in bio_tab_selectors:
                try:
                    bio_tab = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    self.driver.execute_script("arguments[0].click();", bio_tab)
                    time.sleep(3)
                    bio_clicked = True
                    logger.info("Bio tab clicked")
                    break
                except:
                    continue

            # Look for affiliations in various sections
            affiliation_selectors = [
                "//div[contains(@class, 'affiliation')]",
                "//div[contains(@class, 'institution')]",
                "//div[contains(text(), 'University') or contains(text(), 'College') or contains(text(), 'Institute')]",
                "//p[contains(text(), 'University') or contains(text(), 'College') or contains(text(), 'Institute')]",
                "//span[contains(@class, 'affiliation')]",
                "//div[contains(@class, 'bio')]//div[contains(text(), 'University') or contains(text(), 'College')]",
                "//section[contains(@class, 'bio')]//div[contains(text(), 'University') or contains(text(), 'College')]",
                "//div[contains(@class, 'current')]",
                "//strong[text()='Current:']/following-sibling::text()",
                "//dt[text()='Affiliation']/following-sibling::dd",
                "//label[contains(text(), 'Affiliation')]/following-sibling::div",
                "//div[contains(@class, 'workplace')]",
                "//div[contains(@class, 'employer')]"
            ]

            for selector in affiliation_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        text = element.text.strip()
                        if text and self.is_valid_affiliation(text):
                            logger.info(f"Found affiliation: {text}")
                            return text
                except Exception as e:
                    logger.debug(f"Affiliation selector failed: {e}")
                    continue

            # If Bio tab didn't work, try to find affiliation in the main page content
            page_text = self.driver.find_element(By.TAG_NAME, "body").text
            affiliation = self.extract_affiliation_from_text(page_text)

            if affiliation:
                return affiliation

        except Exception as e:
            logger.error(f"Error extracting affiliation: {e}")

        return None

    def is_valid_affiliation(self, text):
        """Check if text looks like a valid affiliation"""
        if not text or len(text) < 10:
            return False

        institution_keywords = [
            'university', 'college', 'institute', 'school', 'department',
            'faculty', 'center', 'centre', 'laboratory', 'lab',
            'academy', 'foundation', 'hospital', 'medical', 'clinic',
            'research', 'sciences'
        ]

        text_lower = text.lower()
        return any(keyword in text_lower for keyword in institution_keywords)

    def extract_affiliation_from_text(self, text):
        """Extract affiliation from page text using patterns"""
        try:
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if self.is_valid_affiliation(line) and len(line) < 200:
                    return line
        except Exception as e:
            logger.debug(f"Error extracting from text: {e}")
        return None

    def scrape_all_members(self, url):
        """Main scraping function"""
        try:
            # Get all member cards
            member_cards = self.get_all_member_cards(url)

            if not member_cards:
                logger.error("No member cards found")
                return

            logger.info(f"Starting to process {len(member_cards)} members...")

            # Process each member
            for i, card in enumerate(member_cards, 1):
                logger.info(f"Processing member {i}/{len(member_cards)}")

                member_info = self.extract_member_info(card)

                if member_info:
                    self.members_data.append(member_info)
                    logger.info(f"✓ Added: {member_info['name']}")
                else:
                    logger.warning(f"✗ Failed to extract info for member {i}")

                # Small delay between members to avoid being blocked
                time.sleep(3)

            logger.info(f"Completed processing. Total members collected: {len(self.members_data)}")

        except Exception as e:
            logger.error(f"Error in scrape_all_members: {e}")

    def save_to_excel(self, filename='frontiers_members_affiliations.xlsx'):
        """Save data to Excel file"""
        if not self.members_data:
            logger.warning("No data to save")
            return None

        # Sort by name
        self.members_data.sort(key=lambda x: x['name'].lower())

        # Create DataFrame
        df = pd.DataFrame(self.members_data)

        # Remove duplicates
        df = df.drop_duplicates(subset=['name'])

        # Add additional columns
        df['Has Affiliation'] = df['affiliation'].apply(lambda x: 'Yes' if x != 'Not found' else 'No')

        # Reorder columns
        df = df[['name', 'affiliation', 'Has Affiliation', 'url']]
        df.columns = ['Name', 'Affiliation', 'Has Affiliation', 'Profile URL']

        # Save to Excel
        df.to_excel(filename, index=False)

        # Print summary
        print(f"\n" + "=" * 70)
        print(f"🎓 FRONTIERS EDITORIAL BOARD SCRAPING COMPLETED!")
        print(f"=" * 70)
        print(f"📊 Total members processed: {len(df)}")
        print(f"🏫 Members with affiliations found: {len(df[df['Has Affiliation'] == 'Yes'])}")
        print(
            f"⚡ Success rate: {len(df[df['Has Affiliation'] == 'Yes']) / len(df) * 100:.1f}%" if len(df) > 0 else "N/A")
        print(f"💾 Data saved to: {filename}")
        print(f"=" * 70)

        # Show sample results
        if not df.empty:
            print(f"\n📋 Sample results (sorted alphabetically):")
            for idx, row in df.head(10).iterrows():
                print(f"\n{idx + 1}. {row['Name']}")
                print(f"   🏫 Affiliation: {row['Affiliation']}")

        return df

    def close(self):
        """Close browser"""
        if self.driver:
            self.driver.quit()


def main():
    """Main function"""
    url = "https://www.frontiersin.org/journals/behavioral-economics/editors"

    scraper = None
    try:
        print("🎓 Starting Frontiers Editorial Board Scraper...")
        print(f"🔗 Target URL: {url}")
        print("📝 Will extract names and affiliations from member profiles...")
        print("-" * 60)

        # Initialize scraper (set headless=False to see browser in action)
        scraper = FrontiersEditorScraper(headless=False)

        # Start timing
        start_time = time.time()

        # Scrape all members
        scraper.scrape_all_members(url)

        # Calculate execution time
        end_time = time.time()
        execution_time = end_time - start_time

        # Save results
        df = scraper.save_to_excel('frontiers_behavioral_economics_editors.xlsx')

        if df is not None and not df.empty:
            print(f"\n✅ SUCCESS! Scraped {len(df)} members in {execution_time / 60:.2f} minutes!")
            affiliations_found = len(df[df['Has Affiliation'] == 'Yes'])
            print(f"🎯 Found affiliations for {affiliations_found} members")
        else:
            print("❌ No data was scraped. Please check the website structure.")

    except KeyboardInterrupt:
        print("\n⏹️  Scraping interrupted by user.")
        if scraper and scraper.members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('frontiers_editors_interrupted.xlsx')
    except Exception as e:
        logger.error(f"Error in main execution: {e}")
        print(f"❌ An error occurred: {e}")
        if scraper and scraper.members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('frontiers_editors_error.xlsx')

    finally:
        if scraper:
            print("\n🔄 Cleaning up...")
            scraper.close()
            print("✅ Browser closed successfully!")


if __name__ == "__main__":
    main()