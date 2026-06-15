import time
import pandas as pd
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class MDPIAffiliationScraper:
    def __init__(self, headless=True):
        self.driver = None
        self.all_members_data = []  # Changed to all_members_data to collect from all pages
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
        chrome_options.add_argument('--disable-plugins')
        chrome_options.add_argument('--disable-popup-blocking')
        chrome_options.add_argument('--disable-notifications')
        chrome_options.add_argument('--enable-automation')
        chrome_options.page_load_strategy = 'eager'

        # User agent
        chrome_options.add_argument(
            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

        if self.headless:
            chrome_options.add_argument('--headless')

        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.set_page_load_timeout(15)
            self.driver.implicitly_wait(3)
            logger.info("Chrome WebDriver initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Chrome WebDriver: {e}")
            raise

    def extract_affiliation_from_container(self, container):
        """Extract member name and affiliation from container element"""
        try:
            text = container.text.strip()
            text_lines = [line.strip() for line in text.split('\n') if line.strip()]

            if len(text_lines) < 2:
                return None, None

            # Find the name (usually contains Prof. or Dr.)
            name = ""
            name_index = -1
            for i, line in enumerate(text_lines):
                if ('Prof.' in line or 'Dr.' in line) and len(line) < 150:
                    name = line.strip()
                    name_index = i
                    break

            if not name or name_index == -1:
                return None, None

            # Find affiliation - it's usually after name and role, before "Interests"
            affiliation = ""

            # Look through lines after the name
            for i in range(name_index + 1, len(text_lines)):
                line = text_lines[i].strip()

                # Skip if it's a role (Editor-in-Chief, Website, etc.)
                if any(role in line for role in ['Editor-in-Chief', 'Website', 'Special Issues', 'Collections']):
                    continue

                # Stop if we hit interests
                if line.lower().startswith('interests:') or line.lower().startswith('interest:'):
                    break

                # Check if this line looks like an affiliation
                if self.is_valid_affiliation_line(line):
                    affiliation = line
                    break

            # If no single line affiliation found, try to combine lines
            if not affiliation:
                potential_affiliation_lines = []
                collecting = False

                for i in range(name_index + 1, len(text_lines)):
                    line = text_lines[i].strip()

                    # Skip role lines
                    if any(role in line for role in ['Editor-in-Chief', 'Website', 'Special Issues', 'Collections']):
                        continue

                    # Stop at interests
                    if line.lower().startswith('interests:') or line.lower().startswith('interest:'):
                        break

                    # Start collecting if we find institution keywords
                    if any(keyword in line.lower() for keyword in
                           ['university', 'college', 'institute', 'school', 'department', 'faculty', 'center',
                            'centre']):
                        collecting = True

                    if collecting:
                        potential_affiliation_lines.append(line)

                        # If this line ends the affiliation (has address/country), break
                        if self.looks_like_address_end(line):
                            break

                if potential_affiliation_lines:
                    affiliation = ' '.join(potential_affiliation_lines)

            # Clean up the affiliation
            if affiliation:
                affiliation = self.clean_affiliation(affiliation)

            return name, affiliation

        except Exception as e:
            logger.error(f"Error extracting from container: {e}")
            return None, None

    def is_valid_affiliation_line(self, line):
        """Check if a line looks like an affiliation"""
        if not line or len(line) < 10:
            return False

        # Must contain institution keywords
        institution_keywords = [
            'university', 'college', 'institute', 'school', 'department',
            'faculty', 'center', 'centre', 'laboratory', 'lab',
            'academy', 'foundation', 'hospital', 'clinic', 'medical'
        ]

        line_lower = line.lower()
        has_institution = any(keyword in line_lower for keyword in institution_keywords)

        if not has_institution:
            return False

        # Should not be navigation or button text
        exclude_keywords = [
            'website', 'click', 'button', 'link', 'view', 'see', 'more',
            'special issues', 'collections', 'topics', 'editor'
        ]

        has_exclude = any(keyword in line_lower for keyword in exclude_keywords)

        return not has_exclude

    def looks_like_address_end(self, line):
        """Check if line looks like the end of an address (country, postal code)"""
        line_lower = line.lower()

        # Common country names and patterns
        countries = [
            'usa', 'united states', 'uk', 'united kingdom', 'canada', 'australia',
            'germany', 'france', 'italy', 'spain', 'sweden', 'norway', 'denmark',
            'finland', 'netherlands', 'belgium', 'switzerland', 'austria',
            'japan', 'china', 'india', 'south korea', 'singapore', 'brazil',
            'pakistan', 'korea', 'mexico', 'argentina', 'colombia', 'chile',
            'egypt', 'south africa', 'nigeria', 'kenya', 'turkey', 'greece',
            'poland', 'czech republic', 'hungary', 'ireland', 'new zealand'
        ]

        # Check for country names
        if any(country in line_lower for country in countries):
            return True

        # Check for postal code patterns
        postal_patterns = [
            r'\b\d{5}\b',  # US zip
            r'\b\d{5}-\d{4}\b',  # US zip+4
            r'\b[A-Z]\d[A-Z] \d[A-Z]\d\b',  # Canadian postal
            r'\b\d{4,5}\s+[A-Z][a-z]+\b',  # European style
            r'\b\d{6}\b', # Indian, Chinese, etc.
            r'\b[A-PR-UWYZ]([0-9]{1,2}|([A-HK-Y][0-9]|[A-HK-Y][0-9]([0-9]|[ABEHMNPRV-Y]))|[0-9][A-HJKPS-UW]|[0-9][ABEHJKPS-UW][ABEHJKPS-UW]) [0-9][ABD-HJLNP-UW-Z]{2}\b' # UK postal codes
        ]

        for pattern in postal_patterns:
            if re.search(pattern, line):
                return True

        return False

    def clean_affiliation(self, affiliation):
        """Clean and format affiliation text"""
        if not affiliation:
            return ""

        # Remove extra whitespace
        affiliation = re.sub(r'\s+', ' ', affiliation.strip())

        # Remove trailing punctuation except important ones
        affiliation = re.sub(r'[,;]+$', '', affiliation)

        return affiliation

    def quick_cookie_accept(self):
        """Quick cookie acceptance"""
        try:
            selectors = [
                "button[id*='accept']",
                "button[class*='accept']",
                "a[id*='accept']",
                "a[class*='accept']",
                "button:contains('Accept')",
                "button:contains('OK')",
                "a:contains('Accept')",
                "a:contains('OK')"
            ]

            for selector in selectors:
                try:
                    # Using XPath for :contains() due to lack of direct CSS support in Selenium
                    if ":contains" in selector:
                        elements = self.driver.find_elements(By.XPATH, f"//{selector.split(':')[0]}[contains(text(), '{selector.split('(')[1].replace(')','')}')]")
                    else:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)

                    for element in elements:
                        if element.is_displayed() and element.is_enabled():
                            element.click()
                            logger.info(f"Accepted cookies using selector: {selector}")
                            return True
                except Exception as e:
                    # logger.debug(f"Cookie selector '{selector}' failed: {e}")
                    continue
        except Exception as e:
            logger.error(f"Error in quick_cookie_accept: {e}")
        return False


    def get_members_from_single_page(self, url):
        """Extract all members and their affiliations from a single page"""
        page_members_data = []
        try:
            logger.info(f"Loading page: {url}")
            self.driver.get(url)

            # Wait and accept cookies
            time.sleep(2) # Give some time for cookie banner to appear
            self.quick_cookie_accept()

            # Wait for content to load
            WebDriverWait(self.driver, 15).until( # Increased wait time
                EC.presence_of_element_located(
                    (By.XPATH, "//h2[contains(text(), 'Members') or contains(text(), 'Editor')] | //div[contains(@class, 'editor-profile') or contains(@class, 'member-profile')]"))
            )

            # Scroll to load all content
            last_height = self.driver.execute_script("return document.body.scrollHeight")
            while True:
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(3) # Give time for new content to load
                new_height = self.driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    break
                last_height = new_height
            logger.info("Scrolled to bottom of the page.")


            # Find all member containers
            # Try different selectors for member containers
            member_selectors = [
                "//div[contains(@class, 'editor-profile') or contains(@class, 'member-profile')]", # MDPI specific profiles
                "//div[contains(@class, 'member')]",
                "//div[contains(., 'Prof.') or contains(., 'Dr.') and contains(@class, 'col-')]", # General div with Prof/Dr and column class
                "//div[contains(@class, 'row') and (contains(., 'Prof.') or contains(., 'Dr.'))]", # Rows that might contain member info
                "//li[contains(., 'Prof.') or contains(., 'Dr.')]", # List items
                "//tr[contains(., 'Prof.') or contains(., 'Dr.')]"  # In case it's in a table
            ]

            all_containers = []
            for selector in member_selectors:
                try:
                    containers = self.driver.find_elements(By.XPATH, selector)
                    all_containers.extend(containers)
                except Exception as e:
                    logger.debug(f"Selector '{selector}' found no elements or caused error: {e}")
                    continue

            # Remove duplicates based on text content and filter by length
            unique_containers = []
            seen_texts = set()
            for container in all_containers:
                try:
                    text = container.text.strip()
                    # Filter out containers that are too short to be a full member profile
                    if text and text not in seen_texts and len(text) > 100: # Increased minimum text length
                        seen_texts.add(text)
                        unique_containers.append(container)
                except Exception as e:
                    logger.debug(f"Error processing container text for uniqueness: {e}")
                    continue

            logger.info(f"Found {len(unique_containers)} potential member containers on this page")

            for i, container in enumerate(unique_containers):
                try:
                    name, affiliation = self.extract_affiliation_from_container(container)

                    if name:
                        member_data = {
                            'name': name,
                            'affiliation': affiliation if affiliation else 'Not found',
                            'page_url': url,
                            'container_index': i
                        }
                        page_members_data.append(member_data)
                        logger.info(f"Extracted: {name} -> {affiliation}")

                except Exception as e:
                    logger.error(f"Error processing container {i} on {url}: {e}")
                    continue

            logger.info(f"Successfully extracted {len(page_members_data)} members from {url}")
            return page_members_data

        except TimeoutException:
            logger.error(f"Timeout occurred while loading or waiting for elements on {url}. Skipping this page.")
            return []
        except WebDriverException as e:
            logger.error(f"WebDriver error on {url}: {e}. Skipping this page.")
            return []
        except Exception as e:
            logger.error(f"General error getting members from {url}: {e}. Skipping this page.")
            return []

    def scrape_all_pages(self, base_url, start_page, end_page):
        """Scrape members from a range of pages"""
        for page_no in range(start_page, end_page + 1):
            url = f"{base_url}?page_no={page_no}"
            members_on_page = self.get_members_from_single_page(url)
            self.all_members_data.extend(members_on_page)
            time.sleep(2) # Be polite and wait between pages

        logger.info(f"Finished scraping all specified pages. Total members collected: {len(self.all_members_data)}")


    def save_to_excel(self, filename='mdpi_members_affiliations.xlsx'):
        """Save data to Excel file"""
        if not self.all_members_data:
            logger.warning("No data to save")
            return None

        # Prepare data for Excel
        excel_data = []
        for member in self.all_members_data:
            excel_data.append({
                'Name': member['name'],
                'Affiliation': member['affiliation'],
                'Has Affiliation': 'Yes' if member['affiliation'] != 'Not found' else 'No',
                'Source URL': member['page_url']
            })

        df = pd.DataFrame(excel_data)
        df = df.drop_duplicates(subset=['Name', 'Affiliation']) # Consider both name and affiliation for duplicates
        df.to_excel(filename, index=False)

        # Print summary
        print(f"\n" + "=" * 70)
        print(f"🎓 MDPI AFFILIATION SCRAPING COMPLETED!")
        print(f"=" * 70)
        print(f"📊 Total unique members processed: {len(df)}")
        print(f"🏫 Members with affiliations found: {len(df[df['Has Affiliation'] == 'Yes'])}")
        print(f"⚡ Success rate: {len(df[df['Has Affiliation'] == 'Yes']) / len(df) * 100:.1f}%" if len(df) > 0 else "N/A")
        print(f"💾 Data saved to: {filename}")
        print(f"=" * 70)

        # Show sample results
        if not df.empty:
            print(f"\n📋 Sample results:")
            for idx, row in df.head(10).iterrows():
                print(f"\n{idx + 1}. {row['Name']}")
                print(f"   🏫 Affiliation: {row['Affiliation']}")
                print(f"   🔗 Source: {row['Source URL']}")

        # Institution statistics
        with_affiliations = df[df['Has Affiliation'] == 'Yes']
        if len(with_affiliations) > 0:
            institution_types = {}
            for affiliation in with_affiliations['Affiliation']:
                affiliation_lower = affiliation.lower()
                if 'university' in affiliation_lower:
                    institution_types['University'] = institution_types.get('University', 0) + 1
                elif 'college' in affiliation_lower:
                    institution_types['College'] = institution_types.get('College', 0) + 1
                elif 'institute' in affiliation_lower:
                    institution_types['Institute'] = institution_types.get('Institute', 0) + 1
                elif 'school' in affiliation_lower:
                    institution_types['School'] = institution_types.get('School', 0) + 1
                elif 'hospital' in affiliation_lower or 'medical' in affiliation_lower:
                    institution_types['Medical/Hospital'] = institution_types.get('Medical/Hospital', 0) + 1
                elif 'department' in affiliation_lower or 'faculty' in affiliation_lower:
                    institution_types['Department/Faculty (within institution)'] = institution_types.get('Department/Faculty (within institution)', 0) + 1
                elif 'center' in affiliation_lower or 'centre' in affiliation_lower or 'lab' in affiliation_lower or 'laboratory' in affiliation_lower:
                    institution_types['Research Center/Lab'] = institution_types.get('Research Center/Lab', 0) + 1
                else:
                    institution_types['Other'] = institution_types.get('Other', 0) + 1

            print(f"\n🏛️ Institution types found:")
            for inst_type, count in sorted(institution_types.items(), key=lambda x: x[1], reverse=True):
                print(f"   {inst_type}: {count} affiliations")

        return df

    def close(self):
        """Close browser"""
        if self.driver:
            self.driver.quit()


def main():
    """Main function"""
    base_url = "http://mdpi.com/journal/energies/editors" # Base URL without page_no parameter
    start_page = 1
    end_page = 50 # Set the last page you want to scrape

    scraper = None
    try:
        print("🎓 Starting MDPI Affiliation Scraper...")
        print(f"🔄 Iterating from page {start_page} to {end_page}...")
        print("📝 Looking for text between name/role and interests section...")
        print("-" * 60)

        # Initialize scraper
        scraper = MDPIAffiliationScraper(headless=True) # Set to True for headless Browse

        # Start timing
        start_time = time.time()

        # Scrape all members from all specified pages
        scraper.scrape_all_pages(base_url, start_page, end_page)

        # Calculate execution time
        end_time = time.time()
        execution_time = end_time - start_time

        # Save results
        df = scraper.save_to_excel('EEAF_MultiPage_Output.xlsx')

        if df is not None and not df.empty:
            print(f"\n✅ SUCCESS! Scraped {len(df)} unique members in {execution_time:.2f} seconds!")
            affiliations_found = len(df[df['Has Affiliation'] == 'Yes'])
            print(f"🎯 Found affiliations for {affiliations_found} members")
        else:
            print("❌ No data was scraped. Please check the website structure or page range.")

    except KeyboardInterrupt:
        print("\n⏹️  Scraping interrupted by user.")
        if scraper and scraper.all_members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('EEAF_MultiPage_Output_Interrupted.xlsx')
    except Exception as e:
        logger.error(f"Error in main execution: {e}")
        print(f"❌ An error occurred: {e}")
        if scraper and scraper.all_members_data:
            print("💾 Saving current progress...")
            scraper.save_to_excel('EEAF_MultiPage_Output_Error.xlsx')

    finally:
        if scraper:
            print("\n🔄 Cleaning up...")
            scraper.close()
            print("✅ Browser closed successfully!")


if __name__ == "__main__":
    main()