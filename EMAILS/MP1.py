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
from concurrent.futures import ThreadPoolExecutor
import threading
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class OptimizedMDPIScraper:
    def __init__(self, headless=True, max_workers=3):
        self.driver = None
        self.members_data = []
        self.headless = headless
        self.max_workers = max_workers
        self.main_page_url = ""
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
        chrome_options.add_argument('--safebrowsing-disable-auto-update')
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
            except:
                pass

            # If no emails found with requests, try Selenium (slower but more thorough)
            if not emails:
                try:
                    logger.info(f"Using Selenium for: {member_name}")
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
                                button.click()
                                time.sleep(1)
                                new_text = self.driver.find_element(By.TAG_NAME, "body").text
                                emails.update(self.extract_emails_from_text(new_text))
                                break  # Only try first successful button
                            except:
                                continue
                    except:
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

            logger.info(f"Found {len(valid_emails)} emails for {member_name}: {valid_emails}")
            return valid_emails

        except Exception as e:
            logger.error(f"Error extracting emails from {url}: {e}")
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
            'contact@example', 'info@example', 'support@example'
        ]

        email_lower = email.lower()
        return any(fp in email_lower for fp in false_positives)

    def quick_cookie_accept(self):
        """Quick cookie acceptance"""
        try:
            # Common cookie selectors (most common first)
            selectors = [
                "button:contains('Accept')", "button:contains('OK')",
                "[id*='accept' i]", "[class*='accept' i]",
                ".cookie-accept", "#cookie-accept"
            ]

            for selector in selectors[:3]:  # Only try first 3
                try:
                    element = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if element.is_displayed():
                        element.click()
                        return True
                except:
                    continue
        except:
            pass
        return False

    def get_members_from_main_page(self, url):
        """Get all members from main page - optimized"""
        try:
            logger.info(f"Loading main page: {url}")
            self.main_page_url = url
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
            time.sleep(1)

            members = []
            member_containers = self.driver.find_elements(By.XPATH,
                                                          "//div[contains(., 'Prof.') or contains(., 'Dr.')]")

            logger.info(f"Found {len(member_containers)} potential member containers")

            for i, container in enumerate(member_containers):
                try:
                    text = container.text.strip()

                    if (len(text) > 100 and
                            ('University' in text or 'College' in text or 'Institute' in text or 'Department' in text)):

                        # Extract member name
                        name = ""
                        text_lines = text.split('\n')
                        for line in text_lines[:5]:
                            line = line.strip()
                            if ('Prof.' in line or 'Dr.' in line) and len(line) < 100:
                                name = line
                                break

                        if name:
                            # Look for Website button
                            try:
                                website_button = container.find_element(By.XPATH, ".//a[contains(text(), 'Website')]")
                                website_url = website_button.get_attribute('href')

                                if website_url and website_url != '#':
                                    members.append({
                                        'name': name.strip(),
                                        'website_url': website_url,
                                        'container_index': i
                                    })
                                    logger.info(f"Found member: {name} -> {website_url}")

                            except NoSuchElementException:
                                members.append({
                                    'name': name.strip(),
                                    'website_url': None,
                                    'container_index': i
                                })

                except Exception as e:
                    logger.error(f"Error processing container {i}: {e}")
                    continue

            logger.info(f"Total members found: {len(members)}")
            return members

        except Exception as e:
            logger.error(f"Error getting members from main page: {e}")
            return []

    def process_member_batch(self, members_batch):
        """Process a batch of members for parallel processing"""
        batch_results = []

        for member in members_batch:
            try:
                logger.info(f"Processing: {member['name']}")

                member_data = {
                    'name': member['name'],
                    'website_url': member.get('website_url', ''),
                    'emails': [],
                    'primary_email': ''
                }

                if member['website_url']:
                    emails = self.extract_emails_fast(member['website_url'], member['name'])
                    member_data['emails'] = emails
                    member_data['primary_email'] = emails[0] if emails else ''

                batch_results.append(member_data)

            except Exception as e:
                logger.error(f"Error processing member {member['name']}: {e}")
                batch_results.append({
                    'name': member['name'],
                    'website_url': member.get('website_url', ''),
                    'emails': [],
                    'primary_email': ''
                })

        return batch_results

    def scrape_all_members(self, url):
        """Main optimized scraping function"""
        try:
            # Get all members
            members = self.get_members_from_main_page(url)

            if not members:
                logger.error("No members found on main page")
                return []

            # Filter members with websites
            members_with_websites = [m for m in members if m.get('website_url')]
            logger.info(f"Processing {len(members_with_websites)} members with websites")

            # Process all members sequentially (Selenium can't handle parallel well)
            for i, member in enumerate(members_with_websites):
                try:
                    logger.info(f"Processing member {i + 1}/{len(members_with_websites)}: {member['name']}")

                    member_data = {
                        'name': member['name'],
                        'website_url': member['website_url'],
                        'emails': [],
                        'primary_email': ''
                    }

                    emails = self.extract_emails_fast(member['website_url'], member['name'])
                    member_data['emails'] = emails
                    member_data['primary_email'] = emails[0] if emails else ''

                    self.members_data.append(member_data)

                    # Save progress every 10 members
                    if i % 10 == 0:
                        self.save_progress()

                except Exception as e:
                    logger.error(f"Error processing member {member['name']}: {e}")
                    continue

            return self.members_data

        except Exception as e:
            logger.error(f"Error in scraping all members: {e}")
            return []

    def save_progress(self):
        """Save current progress to Excel"""
        if self.members_data:
            try:
                excel_data = []
                for member in self.members_data:
                    excel_data.append({
                        'Name': member['name'],
                        'Primary Email': member['primary_email'],
                        'All Emails': ', '.join(member['emails']) if member['emails'] else '',
                        'Website URL': member['website_url'],
                        'Email Count': len(member['emails'])
                    })

                df = pd.DataFrame(excel_data)
                df.to_excel('mdpi_members_progress.xlsx', index=False)
                logger.info(f"Progress saved: {len(df)} members")
            except Exception as e:
                logger.error(f"Error saving progress: {e}")

    def save_to_excel(self, filename='mdpi_bioengineering_members_emails_optimized.xlsx'):
        """Save final data to Excel file"""
        if not self.members_data:
            logger.warning("No data to save")
            return None

        # Prepare data for Excel
        excel_data = []
        for member in self.members_data:
            excel_data.append({
                'Name': member['name'],
                'Primary Email': member['primary_email'],
                'All Emails': ', '.join(member['emails']) if member['emails'] else '',
                'Website URL': member['website_url'],
                'Email Count': len(member['emails'])
            })

        df = pd.DataFrame(excel_data)
        df = df.drop_duplicates(subset=['Name'])
        df.to_excel(filename, index=False)

        # Print enhanced summary
        print(f"\n" + "=" * 70)
        print(f"🚀 OPTIMIZED SCRAPING COMPLETED!")
        print(f"=" * 70)
        print(f"📊 Total members processed: {len(df)}")
        print(f"📧 Members with emails found: {len(df[df['Primary Email'] != ''])}")
        print(f"🌍 Total unique emails extracted: {df['Email Count'].sum()}")
        print(f"⚡ Success rate: {len(df[df['Primary Email'] != '']) / len(df) * 100:.1f}%")
        print(f"💾 Data saved to: {filename}")
        print(f"=" * 70)

        # Show sample results with email domains
        if not df.empty:
            print(f"\n📋 Sample results:")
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
    """Optimized main function"""
    url = "http://mdpi.com/journal/energies/editors?page_no=11"

    scraper = None
    try:
        print("🚀 Starting OPTIMIZED MDPI Email Scraper...")
        print("⚡ Enhanced with:")
        print("   • 20+ international email patterns")
        print("   • University & government domains")
        print("   • Obfuscated email formats")
        print("   • Faster page loading")
        print("   • Dual extraction (requests + selenium)")
        print("   • Smart false-positive filtering")
        print("-" * 60)

        # Initialize optimized scraper
        scraper = OptimizedMDPIScraper(headless=False, max_workers=3)

        # Start timing
        start_time = time.time()

        # Scrape all members
        data = scraper.scrape_all_members(url)

        # Calculate execution time
        end_time = time.time()
        execution_time = end_time - start_time

        # Save final results
        df = scraper.save_to_excel('EE21.xlsx')

        if df is not None and not df.empty:
            print(f"\n✅ SUCCESS! Scraped {len(df)} members in {execution_time / 60:.2f} minutes!")
            print(f"⚡ Average time per member: {execution_time / len(df):.2f} seconds")

            # Performance summary
            emails_found = len(df[df['Primary Email'] != ''])
            total_emails = df['Email Count'].sum()
            print(f"📈 Performance Summary:")
            print(f"   • {emails_found}/{len(df)} members with emails ({emails_found / len(df) * 100:.1f}%)")
            print(f"   • {total_emails} total emails extracted")
            print(
                f"   • Average {total_emails / emails_found:.1f} emails per successful member" if emails_found > 0 else "")
        else:
            print("❌ No data was scraped. Please check the website or try again.")

    except KeyboardInterrupt:
        print("\n⏹️  Scraping interrupted by user.")
        if scraper and scraper.members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('EE211.xlsx')
    except Exception as e:
        logger.error(f"Error in main execution: {e}")
        print(f"❌ An error occurred: {e}")
        if scraper and scraper.members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('EE211.xlsx')

    finally:
        if scraper:
            print("\n🔄 Cleaning up...")
            scraper.close()
            print("✅ Browser closed successfully!")


if __name__ == "__main__":
    main()