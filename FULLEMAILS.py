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
from selenium.webdriver.common.keys import Keys
import logging
from concurrent.futures import ThreadPoolExecutor # Keeping this import, though Selenium's single-driver nature makes it less useful for parallel *Browse*
import threading # Keeping this import
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class OptimizedMDPIScraper:
    def __init__(self, headless=True): # Removed max_workers from __init__ as parallel Browse isn't feasible with one Selenium instance
        self.driver = None
        self.all_scraped_members_data = [] # Changed to store final results from all pages and all member processing
        self.headless = headless
        self.main_page_base_url = "" # To store the base URL for context
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.setup_driver()

    def setup_driver(self):
        """Setup Chrome WebDriver with optimized options for speed"""
        chrome_options = Options()

        # Performance optimizations
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        # Re-enabling web security, JS, CSS, images might be necessary for complex sites,
        # but for simple text extraction from known MDPI structure, disabling is fine.
        # For general web scraping, these are often too aggressive.
        # I'll keep them as per your original request, but note they can break sites.
        chrome_options.add_argument('--disable-web-security')
        chrome_options.add_argument('--disable-features=VizDisplayCompositor')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-plugins')
        chrome_options.add_argument('--disable-images')  # Don't load images for speed
        chrome_options.add_argument('--disable-javascript')  # Disable JS for faster loading
        chrome_options.add_argument('--disable-css')  # Disable CSS for faster loading
        chrome_options.add_argument('--disable-popup-blocking')
        chrome_options.add_argument('--disable-notifications')
        chrome_options.add_argument('--disable-background-networking')
        chrome_options.add_argument('--disable-background-timer-throttling')
        chrome_options.add_argument('--disable-renderer-backgrounding')
        chrome_options.add_argument('--disable-backgrounding-occluded-windows')
        chrome_options.add_argument('--disable-client-side-phishing-detection')
        chrome_options.add_argument('--disable-component-update')
        chrome_options.add_argument('--disable-default-apps')
        chrome_options.add_argument('--disable-domain-reliability')
        chrome_options.add_argument('--disable-features=TranslateUI')
        chrome_options.add_argument('--disable-hang-monitor')
        chrome_options.add_argument('--disable-ipc-flooding-protection')
        chrome_options.add_argument('--disable-logging')
        chrome_options.add_argument('--disable-login-animations')
        chrome_options.add_argument('--disable-popup-blocking')
        chrome_options.add_argument('--disable-prompt-on-repost')
        chrome_options.add_argument('--disable-renderer-backgrounding')
        chrome_options.add_argument('--disable-sync')
        chrome_options.add_argument('--disable-translate')
        chrome_options.add_argument('--metrics-recording-only')
        chrome_options.add_argument('--no-first-run')
        chrome_options.add_argument('--safeBrowse-disable-auto-update')
        chrome_options.add_argument('--enable-automation')
        chrome_options.add_argument('--password-store=basic')
        chrome_options.add_argument('--use-mock-keychain')

        # Page load strategy for speed
        chrome_options.add_argument('--aggressive-cache-discard')
        chrome_options.page_load_strategy = 'eager'  # Don't wait for all resources

        # User agent
        chrome_options.add_argument(
            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

        if self.headless:
            chrome_options.add_argument('--headless')

        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.set_page_load_timeout(10)  # Faster timeout
            self.driver.implicitly_wait(2)  # Shorter implicit wait
            logger.info("Optimized Chrome WebDriver initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Chrome WebDriver: {e}")
            raise

    def get_comprehensive_email_patterns(self):
        """Return comprehensive email regex patterns including international formats"""
        return [
            # Standard email formats
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',

            # Obfuscated formats
            r'\b[A-Za-z0-9._%+-]+\s*\[\s*at\s*\]\s*[A-Za-z0-9.-]+\s*\[\s*dot\s*\]\s*[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+\s*\(\s*at\s*\)\s*[A-Za-z0-9.-]+\s*\(\s*dot\s*\)\s*[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+\s*AT\s*[A-Za-z0-9.-]+\s*DOT\s*[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+\s*@\s*[A-Za-z0-9.-]+\s*\.\s*[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+\s*\*\s*[A-Za-z0-9.-]+\s*\*\s*[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+\s*\#\s*[A-Za-z0-9.-]+\s*\#\s*[A-Za-z]{2,}\b',

            # University and institutional formats
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]*(?:edu|ac|uni)\.[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]*university[A-Za-z0-9.-]*\.[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]*college[A-Za-z0-9.-]*\.[A-Za-z]{2,}\b',

            # International domain formats
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(?:de|fr|uk|jp|cn|kr|in|au|ca|it|es|ru|br|nl|se|no|dk|fi|pl|cz|hu|gr|tr|za|mx|ar|cl|co|pe|ve|eg|ma|ng|ke|gh|tz|ug|zm|zw|bw|mz|sz|ls|mw|mg|mu|sc|re|yt|km|dj|so|et|er|sd|ss|td|cf|cm|gq|ga|cg|cd|ao|na|bj|tg|bf|ne|ml|sn|gm|gw|cv|mr|dz|tn|ly|ma|eh)\b',

            # Government and organization formats
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]*(?:gov|mil|org|int|nato)\.[A-Za-z]{2,}\b',

            # Research and academic specific
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]*(?:research|lab|institute|center|centre)\.[A-Za-z0-9.-]*\.[A-Za-z]{2,}\b',

            # Country-specific academic domains
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.edu\.[A-Za-z]{2}\b',  # .edu.xx
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.ac\.[A-Za-z]{2}\b',  # .ac.xx
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.uni\.[A-Za-z]{2}\b',  # .uni.xx

            # Email with additional characters
            r'\b[A-Za-z0-9._%+\-\'\"]+@[A-Za-z0-9.\-\'\"]+\.[A-Z|a-z]{2,}\b',

            # JavaScript escaped emails
            r'mailto:\s*[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}',

            # HTML entity encoded
            r'\b[A-Za-z0-9._%+-]+&#64;[A-Za-z0-9.-]+&#46;[A-Za-z]{2,}\b',

            # ROT13 or simple substitution (common obfuscation)
            r'\b[A-Za-z0-9._%+-]+\s*\{at\}\s*[A-Za-z0-9.-]+\s*\{dot\}\s*[A-Za-z]{2,}\b',

            # Separated by spaces or special characters
            r'\b[A-Za-z0-9._%+-]+\s+at\s+[A-Za-z0-9.-]+\s+dot\s+[A-Za-z]{2,}\b',
            r'\b[A-Za-z0-9._%+-]+\s*\|\s*[A-Za-z0-9.-]+\s*\|\s*[A-Za-z]{2,}\b',

            # Academic email patterns with common prefixes/suffixes
            r'\b(?:prof|dr|professor|doctor|researcher)\.?[A-Za-z0-9._%+-]*@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',

            # Common email with numbers and underscores
            r'\b[A-Za-z]+[0-9]*[._]?[A-Za-z0-9]*@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        ]

    def extract_emails_fast(self, url, member_name, timeout=5):
        """Fast email extraction using both Selenium and requests"""
        emails = set()

        try:
            # First try with requests (faster)
            try:
                response = self.session.get(url, timeout=timeout)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    page_text = soup.get_text()
                    page_html = str(soup)

                    # Extract emails from both text and HTML
                    for text in [page_text, page_html]:
                        emails.update(self.extract_emails_from_text(text))

                    # Look for mailto links
                    mailto_links = soup.find_all('a', href=re.compile(r'^mailto:', re.I))
                    for link in mailto_links:
                        href = link.get('href', '')
                        email = href.replace('mailto:', '').strip()
                        if self.is_valid_email(email):
                            emails.add(email.lower())
            except requests.exceptions.RequestException as e:
                logger.debug(f"Requests failed for {url}: {e}. Falling back to Selenium.")
                pass # Fallback to Selenium

            # If no emails found or requests failed, try Selenium (slower but more thorough)
            if not emails: # Only try Selenium if requests didn't yield emails
                try:
                    logger.info(f"Using Selenium for: {member_name} at {url}")
                    self.driver.get(url)

                    # Quick wait for page load
                    WebDriverWait(self.driver, 3).until(
                        EC.presence_of_element_located((By.TAG_NAME, "body"))
                    )

                    # Get page content
                    page_source = self.driver.page_source
                    try:
                        page_text = self.driver.find_element(By.TAG_NAME, "body").text
                    except:
                        page_text = ""

                    # Extract emails
                    for text in [page_source, page_text]:
                        if text:
                            emails.update(self.extract_emails_from_text(text))

                    # Look for mailto links
                    try:
                        mailto_elements = self.driver.find_elements(By.XPATH, "//a[starts-with(@href, 'mailto:')]")
                        for element in mailto_elements:
                            href = element.get_attribute('href')
                            if href:
                                email = href.replace('mailto:', '').strip()
                                if self.is_valid_email(email):
                                    emails.add(email.lower())
                    except:
                        pass

                    # Quick check for email reveal buttons
                    try:
                        contact_buttons = self.driver.find_elements(By.XPATH,
                                                                    "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'email') or contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'contact')]")[
                                          :2]  # Limit to 2 buttons

                        for button in contact_buttons:
                            try:
                                if button.is_displayed() and button.is_enabled():
                                    button.click()
                                    time.sleep(1) # Give time for content to appear
                                    new_text = self.driver.find_element(By.TAG_NAME, "body").text
                                    emails.update(self.extract_emails_from_text(new_text))
                                    break  # Only try first successful button
                            except Exception as e:
                                logger.debug(f"Error clicking button: {e}")
                                continue
                    except Exception as e:
                        logger.debug(f"No contact buttons found or error: {e}")
                        pass

                except Exception as e:
                    logger.error(f"Selenium error for {url}: {e}")

            # Filter and validate emails
            valid_emails = []
            for email in emails:
                clean_email = self.clean_email(email)
                if clean_email and self.is_valid_email(clean_email) and not self.is_false_positive(clean_email):
                    valid_emails.append(clean_email)

            # Remove duplicates and sort
            valid_emails = list(set(valid_emails))
            valid_emails.sort()

            logger.info(f"Found {len(valid_emails)} emails for {member_name} from {url}: {valid_emails}")
            return valid_emails

        except Exception as e:
            logger.error(f"Fatal error extracting emails from {url}: {e}")
            return []

    def extract_emails_from_text(self, text):
        """Extract emails from text using comprehensive patterns"""
        emails = set()

        if not text:
            return emails

        patterns = self.get_comprehensive_email_patterns()

        for pattern in patterns:
            try:
                found_emails = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
                for email in found_emails:
                    clean_email = self.clean_email(email)
                    if clean_email:
                        emails.add(clean_email.lower())
            except Exception as e:
                logger.debug(f"Pattern error: {e}")
                continue

        return emails

    def clean_email(self, email):
        """Clean and normalize email address"""
        if not email:
            return None

        # Convert to string and strip
        email = str(email).strip()

        # Handle obfuscated formats
        replacements = {
            '[at]': '@', '(at)': '@', ' at ': '@', ' AT ': '@', '{at}': '@',
            '[dot]': '.', '(dot)': '.', ' dot ': '.', ' DOT ': '.', '{dot}': '.',
            '&#64;': '@', '&#46;': '.', '*': '@', '#': '@', '|': '@',
            ' ': '', '\t': '', '\n': '', '\r': ''
        }

        for old, new in replacements.items():
            email = email.replace(old, new)

        # Remove quotes and extra characters
        email = email.strip('\'"<>()[]{}')

        # Ensure single @ symbol
        if email.count('@') != 1:
            return None

        return email.lower()

    def is_valid_email(self, email):
        """Enhanced email validation"""
        if not email or len(email) < 5:
            return False

        # Basic format check
        pattern = r'^[A-Za-z0-9][A-Za-z0-9._%+-]*[A-Za-z0-9]@[A-Za-z0-9][A-Za-z0-9.-]*[A-Za-z0-9]\.[A-Za-z]{2,}$'
        if not re.match(pattern, email):
            return False

        # Check for valid characters
        local, domain = email.split('@')

        # Local part validation
        if len(local) > 64 or len(domain) > 255:
            return False

        # Domain should have at least one dot
        if '.' not in domain:
            return False

        # Domain parts should not be empty
        domain_parts = domain.split('.')
        if any(len(part) == 0 for part in domain_parts):
            return False

        return True

    def is_false_positive(self, email):
        """Check if email is likely a false positive"""
        false_positives = [
            'example.', 'test.', 'noreply', 'no-reply', 'sample.', 'dummy.',
            'placeholder', 'fake.', 'invalid.', 'none@', 'null@', 'void@',
            'admin@example', 'user@example', 'email@example', 'name@example',
            'contact@example', 'info@example', 'support@example', 'info@mdpi.com',
            'editor@mdpi.com', 'support@mdpi.com', 'website@mdpi.com'
        ]

        email_lower = email.lower()
        return any(fp in email_lower for fp in false_positives)

    def quick_cookie_accept(self):
        """Quick cookie acceptance"""
        try:
            # Common cookie selectors (most common first)
            # Using XPath for contains(text()) due to limitations of CSS selectors
            selectors = [
                "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'accept')]",
                "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'ok')]",
                "//a[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'accept')]",
                "//a[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'ok')]",
                "[id*='accept' i]", "[class*='accept' i]",
                ".cookie-accept", "#cookie-accept"
            ]

            for selector in selectors:
                try:
                    if selector.startswith('//'): # XPath selector
                        elements = self.driver.find_elements(By.XPATH, selector)
                    else: # CSS selector
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)

                    for element in elements:
                        if element.is_displayed() and element.is_enabled():
                            element.click()
                            logger.info(f"Accepted cookies using selector: {selector}")
                            return True
                except Exception as e:
                    logger.debug(f"Cookie selector '{selector}' failed: {e}")
                    continue
        except Exception as e:
            logger.error(f"Error in quick_cookie_accept: {e}")
        return False

    def get_members_from_single_main_page(self, url):
        """Get members (name and website URL) from a single MDPI editor/board page."""
        page_members = []
        try:
            logger.info(f"Loading main page: {url}")
            self.driver.get(url)

            # Quick wait and cookie acceptance
            time.sleep(2)
            self.quick_cookie_accept()

            # Wait for members section
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//h2[contains(text(), 'Members')]"))
            )

            # Quick scroll to load content
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1) # Give a moment for content to load after scroll

            # Find all member containers
            member_containers = self.driver.find_elements(By.XPATH,
                                                          "//div[contains(., 'Prof.') or contains(., 'Dr.') and (contains(@class, 'col-') or contains(@class, 'member-profile'))]")

            logger.info(f"Found {len(member_containers)} potential member containers on {url}")

            for i, container in enumerate(member_containers):
                try:
                    text = container.text.strip()

                    # Basic check for a valid profile text length and presence of common academic keywords
                    if (len(text) > 100 and
                            any(k in text for k in ['University', 'College', 'Institute', 'Department', 'Research'])):

                        # Extract member name (likely first few lines with Prof./Dr.)
                        name = ""
                        text_lines = text.split('\n')
                        for line in text_lines[:5]: # Check first few lines for name
                            line = line.strip()
                            if ('Prof.' in line or 'Dr.' in line) and len(line) < 100:
                                name = line
                                break

                        if name:
                            # Look for Website button or profile link
                            website_url = None
                            try:
                                # Try specific "Website" button
                                website_button = container.find_element(By.XPATH, ".//a[contains(text(), 'Website')]")
                                website_url = website_button.get_attribute('href')
                            except NoSuchElementException:
                                try:
                                    # Try finding a general profile link within the container
                                    # This is a common pattern for MDPI if "Website" isn't explicit
                                    profile_link = container.find_element(By.XPATH, ".//a[contains(@href, '/editors/profile')]")
                                    website_url = profile_link.get_attribute('href')
                                except NoSuchElementException:
                                    pass # No specific link found within this container

                            if website_url and website_url != '#': # Ensure it's a valid link
                                page_members.append({
                                    'name': name.strip(),
                                    'website_url': website_url,
                                    'source_url': url # Track the page where this member was found
                                })
                                logger.debug(f"Found member on {url}: {name} -> {website_url}")
                            elif name: # If name found but no valid website, still add
                                page_members.append({
                                    'name': name.strip(),
                                    'website_url': None,
                                    'source_url': url
                                })

                except Exception as e:
                    logger.error(f"Error processing container {i} on {url}: {e}")
                    continue

            logger.info(f"Collected {len(page_members)} members from {url}")
            return page_members

        except TimeoutException:
            logger.error(f"Timeout occurred while loading or waiting for elements on {url}. Skipping this page.")
            return []
        except WebDriverException as e:
            logger.error(f"WebDriver error on {url}: {e}. Skipping this page.")
            return []
        except Exception as e:
            logger.error(f"General error getting members from {url}: {e}. Skipping this page.")
            return []


    def scrape_all_members_from_pages(self, base_url, start_page, end_page):
        """Scrape members from a range of MDPI editor/board pages, then process their individual websites."""
        all_unique_members = {} # Use a dictionary to store unique members by name, value is the full member dict

        self.main_page_base_url = base_url

        # Phase 1: Collect all member names and their profile URLs from all main pages
        for page_no in range(start_page, end_page + 1):
            page_url = f"{base_url}?page_no={page_no}"
            members_on_page = self.get_members_from_single_main_page(page_url)
            for member in members_on_page:
                # Use name as key, update if a website URL is found (prefer a URL over None)
                if member['name'] not in all_unique_members or member['website_url']:
                    all_unique_members[member['name']] = member
            time.sleep(2) # Be polite between main page requests

        # Convert dictionary values back to a list for processing
        members_to_process = list(all_unique_members.values())
        logger.info(f"Total unique members identified across all pages: {len(members_to_process)}")

        if not members_to_process:
            logger.error("No members found across any of the main pages.")
            return []

        # Phase 2: Visit each unique member's website (if available) and extract emails
        for i, member in enumerate(members_to_process):
            try:
                logger.info(f"Processing member {i + 1}/{len(members_to_process)}: {member['name']}")

                member_data = {
                    'name': member['name'],
                    'website_url': member.get('website_url', ''),
                    'emails': [],
                    'primary_email': '',
                    'source_page': member.get('source_url', self.main_page_base_url) # Track original source page
                }

                if member['website_url']:
                    emails = self.extract_emails_fast(member['website_url'], member['name'])
                    member_data['emails'] = emails
                    member_data['primary_email'] = emails[0] if emails else ''

                self.all_scraped_members_data.append(member_data)

                # Save progress periodically
                if (i + 1) % 10 == 0:
                    self.save_progress()

            except Exception as e:
                logger.error(f"Error processing member {member['name']} for emails: {e}")
                continue

        logger.info(f"Finished processing all members. Total data points collected: {len(self.all_scraped_members_data)}")
        return self.all_scraped_members_data


    def save_progress(self):
        """Save current progress to Excel"""
        if self.all_scraped_members_data:
            try:
                excel_data = []
                for member in self.all_scraped_members_data:
                    excel_data.append({
                        'Name': member['name'],
                        'Primary Email': member['primary_email'],
                        'All Emails': ', '.join(member['emails']) if member['emails'] else '',
                        'Website URL': member['website_url'],
                        'Email Count': len(member['emails']),
                        'Source Main Page': member['source_page']
                    })

                df = pd.DataFrame(excel_data)
                # Remove duplicates based on Name for progress saving to keep file smaller,
                # actual duplicate handling done in final save_to_excel
                df.drop_duplicates(subset=['Name'], inplace=True)
                df.to_excel('mdpi_members_progress_multi_page.xlsx', index=False)
                logger.info(f"Progress saved: {len(df)} unique members to mdpi_members_progress_multi_page.xlsx")
            except Exception as e:
                logger.error(f"Error saving progress: {e}")

    def save_to_excel(self, filename='mdpi_bioengineering_members_emails_optimized_multi_page.xlsx'):
        """Save final data to Excel file"""
        if not self.all_scraped_members_data:
            logger.warning("No data to save")
            return None

        # Prepare data for Excel
        excel_data = []
        for member in self.all_scraped_members_data:
            excel_data.append({
                'Name': member['name'],
                'Primary Email': member['primary_email'],
                'All Emails': ', '.join(member['emails']) if member['emails'] else '',
                'Website URL': member['website_url'],
                'Email Count': len(member['emails']),
                'Source Main Page': member['source_page']
            })

        df = pd.DataFrame(excel_data)
        df = df.drop_duplicates(subset=['Name', 'Primary Email']) # More robust de-duplication
        df.to_excel(filename, index=False)

        # Print enhanced summary
        print(f"\n" + "=" * 70)
        print(f"🚀 OPTIMIZED MULTI-PAGE SCRAPING COMPLETED!")
        print(f"=" * 70)
        print(f"📊 Total unique members processed: {len(df)}")
        print(f"📧 Members with emails found: {len(df[df['Primary Email'] != ''])}")
        print(f"🌍 Total unique emails extracted: {df['Email Count'].sum()}")
        print(f"⚡ Success rate: {len(df[df['Primary Email'] != '']) / len(df) * 100:.1f}%" if len(df) > 0 else "N/A")
        print(f"💾 Data saved to: {filename}")
        print(f"=" * 70)

        # Show sample results with email domains
        if not df.empty:
            print(f"\n📋 Sample results (First 10):")
            for idx, row in df.head(10).iterrows():
                print(f"\n{idx + 1}. {row['Name']}")
                if row['Primary Email']:
                    domain = row['Primary Email'].split('@')[1] if '@' in row['Primary Email'] else 'N/A'
                    print(f"   📧 Primary: {row['Primary Email']} ({domain})")
                    if row['All Emails'] and ',' in row['All Emails']:
                        other_emails = [e.strip() for e in row['All Emails'].split(',') if
                                        e.strip() != row['Primary Email']]
                        if other_emails:
                            print(f"   📧 Additional: {', '.join(other_emails[:3])}")
                else:
                    print(f"   📧 No email found")
                print(f"   🔗 Source Page: {row['Source Main Page']}")


        # Email domain statistics
        if len(df[df['Primary Email'] != '']) > 0:
            domains = df[df['Primary Email'] != '']['Primary Email'].apply(
                lambda x: x.split('@')[1] if '@' in x else 'invalid'
            ).value_counts().head(10)
            print(f"\n🌐 Top email domains found:")
            for domain, count in domains.items():
                print(f"   {domain}: {count} emails")

        return df

    def close(self):
        """Close browser and session"""
        if self.driver:
            self.driver.quit()
        if self.session:
            self.session.close()


def main():
    """Optimized main function for multi-page scraping"""
    # Define the base URL and the page range
    base_url = "http://mdpi.com/journal/energies/editors" # Note: No '?page_no=1' here, it will be added by the scraper
    start_page = 1
    end_page = 50  # Adjust this to the actual number of pages you want to scrape

    scraper = None
    try:
        print("🚀 Starting OPTIMIZED MDPI Email Scraper (Multi-Page Version)...")
        print(f"🔄 Iterating through main editor pages from {start_page} to {end_page} for URL: {base_url}")
        print("⚡ Enhanced with:")
        print("   • 20+ international email patterns")
        print("   • University & government domains")
        print("   • Obfuscated email formats")
        print("   • Faster page loading (initial page load optimizations)")
        print("   • Dual extraction (requests + selenium for member profile pages)")
        print("   • Smart false-positive filtering")
        print("-" * 60)

        # Initialize optimized scraper
        scraper = OptimizedMDPIScraper(headless=True) # Set to True for headless Browse

        # Start timing
        start_time = time.time()

        # Scrape all members from the specified page range
        data = scraper.scrape_all_members_from_pages(base_url, start_page, end_page)

        # Calculate execution time
        end_time = time.time()
        execution_time = end_time - start_time

        # Save final results
        df = scraper.save_to_excel('MDPI_EE_50.xlsx')

        if df is not None and not df.empty:
            print(f"\n✅ SUCCESS! Scraped {len(df)} unique members in {execution_time / 60:.2f} minutes!")
            if len(df) > 0:
                print(f"⚡ Average time per unique member: {execution_time / len(df):.2f} seconds")

            # Performance summary
            emails_found = len(df[df['Primary Email'] != ''])
            total_emails = df['Email Count'].sum()
            print(f"📈 Performance Summary:")
            print(f"   • {emails_found}/{len(df)} unique members with emails ({emails_found / len(df) * 100:.1f}%)")
            print(f"   • {total_emails} total unique emails extracted")
            print(
                f"   • Average {total_emails / emails_found:.1f} emails per successful member" if emails_found > 0 else "")
        else:
            print("❌ No data was scraped. Please check the website, page range, or your internet connection.")

    except KeyboardInterrupt:
        print("\n⏹️  Scraping interrupted by user.")
        if scraper and scraper.all_scraped_members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('MDPI_MultiPage_Emails_Output_Interrupted.xlsx')
    except Exception as e:
        logger.error(f"Error in main execution: {e}")
        print(f"❌ An error occurred: {e}")
        if scraper and scraper.all_scraped_members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('MDPI_MultiPage_Emails_Output_Error.xlsx')

    finally:
        if scraper:
            print("\n🔄 Cleaning up...")
            scraper.close()
            print("✅ Browser closed successfully!")


if __name__ == "__main__":
    main()