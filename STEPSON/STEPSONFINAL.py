import json
import logging
import time
import re
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
import os
import random
from urllib.parse import urljoin, urlparse

# Setup logging with UTF-8 encoding to handle emojis
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('stepstone_scraper.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

ACCEPT_KEYWORDS = [
    "accept all", "alle akzeptieren", "aceptar todo", "tout accepter",
    "akzeptieren", "accept", "agree", "zustimmen", "einverstanden",
    "ok", "verstanden", "cookies akzeptieren", "alle cookies akzeptieren"
]

START_URL = "https://www.stepstone.de/jobs/programmierer-in/in-d%C3%BCsseldorf?radius=100&cityId=426920&searchOrigin=Homepage_top-search&whereType=autosuggest&q=Programmierer%2Fin"

# File to save jobs in real-time
REALTIME_FILE = "stepstone_jobs_realtime.json"

# User agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]


def setup_driver(headless=True):
    """Setup Chrome driver with optimized performance settings"""
    options = webdriver.ChromeOptions()

    # Performance optimization - enable headless by default
    if headless:
        options.add_argument("--headless")
        options.add_argument("--window-size=1920,1080")
    else:
        options.add_argument("--start-maximized")

    # Anti-detection measures
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)

    # Random user agent
    user_agent = random.choice(USER_AGENTS)
    options.add_argument(f"--user-agent={user_agent}")

    # PERFORMANCE OPTIMIZATIONS
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-plugins")
    options.add_argument("--disable-images")  # Speed up loading significantly
    options.add_argument("--disable-web-security")
    options.add_argument("--disable-features=VizDisplayCompositor")
    options.add_argument("--disable-ipc-flooding-protection")
    options.add_argument("--disable-background-timer-throttling")
    options.add_argument("--disable-backgrounding-occluded-windows")
    options.add_argument("--disable-renderer-backgrounding")
    options.add_argument("--disable-background-networking")
    options.add_argument("--aggressive-cache-discard")
    options.add_argument("--memory-pressure-off")

    # Page load strategy for speed
    options.add_argument("--page-load-strategy=eager")

    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)

        # Execute stealth scripts
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        driver.execute_script("Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]})")
        driver.execute_script("Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']})")

        # Optimized timeouts
        driver.set_page_load_timeout(30)  # Reduced timeout
        driver.implicitly_wait(5)  # Reduced wait time

        logging.info(f"Driver setup successful with user agent: {user_agent[:50]}...")
        return driver

    except Exception as e:
        logging.error(f"Failed to setup driver: {e}")
        raise


def safe_get_page(driver, url, max_retries=2):
    """Safely load a page with fewer retries for speed"""
    for attempt in range(max_retries):
        try:
            logging.info(f"Loading page (attempt {attempt + 1}/{max_retries}): {url}")
            driver.get(url)

            # Wait for basic page structure
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            # Minimal delay
            time.sleep(random.uniform(1, 2))
            return True

        except TimeoutException:
            logging.warning(f"Timeout loading page on attempt {attempt + 1}")
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            else:
                return False
        except Exception as e:
            logging.error(f"Error loading page on attempt {attempt + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            else:
                return False

    return False


def initialize_realtime_file():
    """Initialize the real-time JSON file"""
    if os.path.exists(REALTIME_FILE):
        try:
            with open(REALTIME_FILE, 'r', encoding='utf-8') as f:
                existing_jobs = json.load(f)
                logging.info(f"Found existing file with {len(existing_jobs)} jobs")
                return existing_jobs
        except Exception as e:
            logging.warning(f"Existing file corrupted: {e}, starting fresh")

    # Create new file
    with open(REALTIME_FILE, 'w', encoding='utf-8') as f:
        json.dump([], f, indent=4, ensure_ascii=False)
    logging.info("Created new real-time file")
    return []


def append_job_to_file(job_data):
    """Append a single job to the real-time file"""
    try:
        # Read existing data
        with open(REALTIME_FILE, 'r', encoding='utf-8') as f:
            jobs = json.load(f)

        # Append new job
        jobs.append(job_data)

        # Write back to file
        with open(REALTIME_FILE, 'w', encoding='utf-8') as f:
            json.dump(jobs, f, indent=4, ensure_ascii=False)

        logging.info(f"Saved job #{len(jobs)}: {job_data['title']} at {job_data['company']}")

    except Exception as e:
        logging.error(f"Failed to append job to file: {e}")


def enhanced_cookie_handler(driver, max_attempts=2):
    """Faster cookie consent handler"""
    for attempt in range(max_attempts):
        try:
            logging.info(f"Handling cookies (attempt {attempt + 1}/{max_attempts})")
            time.sleep(1)  # Reduced delay

            # Strategy 1: Look for specific Stepstone cookie selectors
            stepstone_selectors = [
                "button[data-at='cookie-accept-all']",
                "button[data-testid='cookie-accept-all']",
                "#ccmgt_explicit_accept",
                "button[id*='accept-all']",
                "button[class*='cookie-accept-all']"
            ]

            for selector in stepstone_selectors:
                try:
                    elements = WebDriverWait(driver, 3).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, selector))
                    )
                    for element in elements:
                        if element.is_displayed() and element.is_enabled():
                            driver.execute_script("arguments[0].click();", element)
                            logging.info(f"Clicked cookie button via selector: {selector}")
                            time.sleep(1)
                            return True
                except:
                    continue

            # Strategy 2: Text-based search (faster)
            try:
                buttons = WebDriverWait(driver, 5).until(
                    EC.presence_of_all_elements_located((By.TAG_NAME, "button"))
                )

                for btn in buttons:
                    try:
                        if not btn.is_displayed() or not btn.is_enabled():
                            continue

                        text = btn.text.strip().lower()
                        if len(text) > 50 or len(text) < 2:
                            continue

                        for keyword in ACCEPT_KEYWORDS:
                            if keyword in text:
                                driver.execute_script("arguments[0].click();", btn)
                                logging.info(f"Clicked cookie accept button: '{text}'")
                                time.sleep(1)
                                return True
                    except:
                        continue
            except:
                pass

            logging.info(f"No cookie buttons found on attempt {attempt + 1}")
            time.sleep(1)

        except Exception as e:
            logging.warning(f"Cookie handler attempt {attempt + 1} failed: {e}")
            time.sleep(1)

    logging.info("Cookie handling completed (no buttons found)")
    return False


def extract_listing_id(url):
    """Extract listing ID from job URL"""
    try:
        patterns = [
            r'/(\d+)/?$',
            r'-(\d+)/?$',
            r'job-(\d+)',
            r'id[=:](\d+)',
            r'--(\d+)-inline',
            r'/stellenanzeigen/(\d+)',
            r'/job/(\d+)'
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        # Fallback to URL segments
        segments = url.rstrip('/').split('/')
        for segment in reversed(segments):
            if segment.isdigit():
                return segment

        # Final fallback to hash
        return str(abs(hash(url)) % 1000000)
    except Exception:
        return str(abs(hash(url)) % 1000000)


def extract_company_and_location(job_element):
    """Enhanced extraction of company and location with better selectors"""
    company = "Company not specified"
    location = "Location not specified"

    try:
        # Get all text content from the job element
        job_text = job_element.text.strip()

        # Strategy 1: Look for specific data attributes and classes
        company_selectors = [
            "span[data-at='company-name']",
            "div[data-at='company-name']",
            "a[data-at='company-name']",
            "[data-testid='company-name']",
            ".company-name",
            ".at-listing__list-icons_company",
            "li[data-genesis-element='TEXT']",
            # New comprehensive selectors
            "div[class*='company']",
            "span[class*='company']",
            "p[class*='company']"
        ]

        for selector in company_selectors:
            try:
                elements = job_element.find_elements(By.CSS_SELECTOR, selector)
                for element in elements:
                    text = element.text.strip()
                    if is_valid_company_name(text):
                        company = text
                        break
                if company != "Company not specified":
                    break
            except:
                continue

        # Strategy 2: Extract from structured data or list items
        if company == "Company not specified":
            try:
                # Look for li elements that might contain company info
                li_elements = job_element.find_elements(By.CSS_SELECTOR, "li")
                for li in li_elements:
                    text = li.text.strip()
                    if is_valid_company_name(text):
                        company = text
                        break
            except:
                pass

        # Strategy 3: Pattern matching in job text
        if company == "Company not specified":
            company_patterns = [
                r'([A-Z][a-zA-Z\s&\.]+(?:GmbH|AG|SE|KG|OHG|GBR|UG|Ltd|Inc|Corp|Group|Holding))',
                r'([A-Z][a-zA-Z\s&\.]{2,30}(?:\s+GmbH|\s+AG|\s+SE))',
                r'(?:bei\s+|at\s+)([A-Z][a-zA-Z\s&\.]{2,50})',
            ]

            for pattern in company_patterns:
                matches = re.findall(pattern, job_text, re.IGNORECASE)
                if matches:
                    potential_company = matches[0].strip()
                    if is_valid_company_name(potential_company):
                        company = potential_company
                        break

        # Location extraction
        location_selectors = [
            "span[data-at='location']",
            "div[data-at='location']",
            "[data-testid='location']",
            ".location",
            ".at-listing__list-icons_location",
            # New comprehensive selectors
            "div[class*='location']",
            "span[class*='location']",
            "p[class*='location']"
        ]

        for selector in location_selectors:
            try:
                elements = job_element.find_elements(By.CSS_SELECTOR, selector)
                for element in elements:
                    text = element.text.strip()
                    if is_valid_location(text):
                        location = text
                        break
                if location != "Location not specified":
                    break
            except:
                continue

        # Location pattern matching if not found
        if location == "Location not specified":
            location_patterns = [
                r'(\d{5}\s+[A-Za-zäöüß\s]+)',  # German postal codes
                r'(Düsseldorf|Köln|München|Berlin|Hamburg|Frankfurt|Stuttgart|Dortmund|Essen|Leipzig|Dresden|Hannover|Nürnberg|Duisburg|Bochum|Wuppertal|Bielefeld|Bonn|Mannheim|Karlsruhe|Wiesbaden|Münster|Aachen|Mönchengladbach|Remote|Homeoffice)',
                r'([A-Za-zäöüß\s]+,\s*Deutschland)',
                r'([A-Za-zäöüß\s]+,\s*Germany)'
            ]

            for pattern in location_patterns:
                matches = re.findall(pattern, job_text, re.IGNORECASE)
                if matches:
                    potential_location = matches[0].strip()
                    if is_valid_location(potential_location):
                        location = potential_location
                        break

    except Exception as e:
        logging.warning(f"Error extracting company/location: {e}")

    return company, location


def is_valid_company_name(text):
    """Check if text looks like a valid company name"""
    if not text or len(text) < 2 or len(text) > 100:
        return False

    # Skip if it looks like location, age, or other job metadata
    skip_words = [
        'vor', 'ago', 'km', 'entfernt', 'remote', 'homeoffice', 'stellenanzeige',
        'job', 'position', 'deutschland', 'germany', 'heute', 'yesterday', 'gestern',
        'new', 'neu', 'hour', 'stunde', 'minute', 'tag', 'day', 'week', 'woche'
    ]

    text_lower = text.lower()
    if any(word in text_lower for word in skip_words):
        return False

    # Positive indicators for company names
    company_indicators = [
        'gmbh', 'ag', 'se', 'kg', 'ohg', 'gbr', 'ug', 'ltd', 'inc', 'corp',
        'group', 'holding', 'solutions', 'systems', 'consulting', 'services',
        'technology', 'software', 'digital', 'tech', 'innovation', 'development'
    ]

    # If it contains company indicators, it's likely a company
    if any(indicator in text_lower for indicator in company_indicators):
        return True

    # If it looks like a proper name (starts with capital letter and reasonable length)
    if text[0].isupper() and 3 <= len(text) <= 50:
        return True

    return False


def is_valid_location(text):
    """Check if text looks like a valid location"""
    if not text or len(text) < 2 or len(text) > 100:
        return False

    # Common German cities and location indicators
    location_indicators = [
        'düsseldorf', 'köln', 'münchen', 'berlin', 'hamburg', 'frankfurt',
        'stuttgart', 'dortmund', 'essen', 'remote', 'homeoffice', 'deutschland',
        'germany', 'nrw', 'bayern', 'baden-württemberg', 'hessen', 'niedersachsen'
    ]

    text_lower = text.lower()
    if any(indicator in text_lower for indicator in location_indicators):
        return True

    # Check for postal code pattern
    if re.match(r'\d{5}\s+[A-Za-zäöüß]', text):
        return True

    return False


def scrape_job_description_fast(driver, job_url, timeout=10):
    """Faster job description scraping with minimal wait times"""
    original_window = driver.current_window_handle
    new_tab = None

    try:
        # Open job detail page in new tab
        driver.execute_script("window.open();")
        new_tab = driver.window_handles[-1]
        driver.switch_to.window(new_tab)

        # Load the job detail page
        if not safe_get_page(driver, job_url, max_retries=1):
            return "Description not available - page load failed"

        # Minimal wait for content
        time.sleep(1)

        # Try multiple selectors for job description
        description_selectors = [
            "div[data-at='job-description']",
            ".job-description",
            "[data-testid='job-description']",
            ".at-section-text-description",
            "#job-description",
            ".jobad-content",
            ".job-content"
        ]

        description = ""
        for selector in description_selectors:
            try:
                desc_element = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                description = desc_element.text.strip()
                if description and len(description) > 50:
                    break
            except:
                continue

        if not description:
            # Quick fallback: get main content
            try:
                main_content = driver.find_element(By.TAG_NAME, "main")
                description = main_content.text.strip()
                if len(description) > 1500:
                    description = description[:1500] + "..."
            except:
                description = "Description not available"

        return description if description else "Description not available"

    except Exception as e:
        logging.warning(f"Failed to scrape job details from {job_url}: {e}")
        return "Description not available"
    finally:
        # Always clean up - close the detail tab and return to main window
        try:
            if new_tab and len(driver.window_handles) > 1:
                driver.close()
                driver.switch_to.window(original_window)
        except Exception as e:
            logging.warning(f"Error cleaning up tabs: {e}")
            try:
                driver.switch_to.window(original_window)
            except:
                pass


def scrape_stepstone():
    """Main scraping function with performance optimizations"""

    # Initialize real-time file
    existing_jobs = initialize_realtime_file()
    existing_urls = {job.get('url', '') for job in existing_jobs}

    driver = None
    total_jobs_scraped = len(existing_jobs)

    try:
        logging.info("Starting optimized Stepstone.de scraper")

        # Setup driver with headless mode for better performance
        driver = setup_driver(headless=True)  # Changed to True for speed

        # Load the initial page
        if not safe_get_page(driver, START_URL):
            raise Exception("Failed to load initial page after multiple attempts")

        # Handle cookies quickly
        enhanced_cookie_handler(driver)

        # Wait for job listings to load
        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "article, .job-element, [data-testid='job-item']"))
            )
        except TimeoutException:
            logging.error("No job listings found on the page")
            raise Exception("No job listings detected")

        page = 1
        consecutive_failures = 0
        max_consecutive_failures = 3
        max_pages = 10  # Limit for testing

        while consecutive_failures < max_consecutive_failures and page <= max_pages:
            logging.info(f"Scraping page {page}...")
            time.sleep(random.uniform(1, 2))  # Reduced delay

            # Try multiple selectors for job listings
            job_selectors = [
                "article[data-at='job-item']",
                "article div[data-at='job-item']",
                ".job-element",
                "[data-testid='job-item']",
                "article.res-1f5d3gc",
                "article",
                ".job-listing"
            ]

            jobs = []
            for selector in job_selectors:
                jobs = driver.find_elements(By.CSS_SELECTOR, selector)
                if jobs:
                    logging.info(f"Found {len(jobs)} jobs using selector: {selector}")
                    break

            if not jobs:
                logging.warning(f"No jobs found on page {page}")
                consecutive_failures += 1

                # Try to refresh or continue
                if consecutive_failures < max_consecutive_failures:
                    time.sleep(3)
                    driver.refresh()
                    time.sleep(3)
                continue

            consecutive_failures = 0
            page_job_count = 0

            for i, job in enumerate(jobs):
                try:
                    logging.info(f"Processing job {i + 1}/{len(jobs)} on page {page}")

                    # Extract title and link with multiple strategies
                    title_selectors = [
                        "h2 a", "h3 a", ".job-title a",
                        "a[data-at='job-title']", "a[data-testid='job-title']",
                        "a[href*='stellenanzeigen']", "a[href*='job']"
                    ]

                    title_element = None
                    for selector in title_selectors:
                        try:
                            title_element = job.find_element(By.CSS_SELECTOR, selector)
                            break
                        except NoSuchElementException:
                            continue

                    if not title_element:
                        logging.warning(f"No title element found for job {i + 1}")
                        continue

                    title = title_element.text.strip()
                    link = title_element.get_attribute("href")

                    if not title or not link:
                        logging.warning(f"Missing title or link for job {i + 1}")
                        continue

                    # Make link absolute if relative
                    if link.startswith('/'):
                        link = urljoin("https://www.stepstone.de", link)

                    if link in existing_urls:
                        logging.info(f"Skipping already processed job: {title}")
                        continue

                    # Use enhanced extraction for company and location
                    company, location = extract_company_and_location(job)

                    # Extract age/date
                    age_selectors = [
                        "span[data-at='listing-age']", "div[data-at='listing-age']",
                        ".listing-age", "[data-testid='listing-age']", ".job-age"
                    ]

                    age = "Age not specified"
                    for selector in age_selectors:
                        try:
                            age_element = job.find_element(By.CSS_SELECTOR, selector)
                            age_text = age_element.text.strip()
                            if age_text:
                                age = age_text
                                break
                        except NoSuchElementException:
                            continue

                    # Get job description with faster method
                    logging.info(f"Fetching description for: {title}")
                    description = scrape_job_description_fast(driver, link)

                    listing_id = extract_listing_id(link)

                    job_data = {
                        "title": title,
                        "company": company,
                        "location": location,
                        "age": age,
                        "description": description,
                        "url": link,
                        "listing_id": listing_id,
                        "scraped_at": datetime.now().isoformat()
                    }

                    # Save job immediately
                    append_job_to_file(job_data)
                    existing_urls.add(link)

                    total_jobs_scraped += 1
                    page_job_count += 1

                    # Minimal delay between jobs
                    time.sleep(random.uniform(0.5, 1))

                except Exception as e:
                    logging.warning(f"Failed to scrape job {i + 1}: {e}")
                    continue

            logging.info(f"Page {page} completed: {page_job_count} new jobs (Total: {total_jobs_scraped})")

            # Try to navigate to next page
            try:
                next_selectors = [
                    "a[data-at='pagination-next']", ".pagination-next",
                    "a[aria-label='Next']", ".next-page", "a[title='Next']",
                    "button[aria-label='Next']"
                ]

                next_btn = None
                for selector in next_selectors:
                    try:
                        next_btn = driver.find_element(By.CSS_SELECTOR, selector)
                        if next_btn.is_displayed() and next_btn.is_enabled():
                            break
                    except NoSuchElementException:
                        continue

                if not next_btn:
                    logging.info("No next button found - reached end")
                    break

                # Check if button is disabled
                btn_class = next_btn.get_attribute("class") or ""
                btn_disabled = next_btn.get_attribute("disabled")
                if "disabled" in btn_class.lower() or btn_disabled:
                    logging.info("Next button is disabled - reached end")
                    break

                # Scroll to button and click
                driver.execute_script("arguments[0].scrollIntoView(true);", next_btn)
                time.sleep(1)
                driver.execute_script("arguments[0].click();", next_btn)

                page += 1
                time.sleep(random.uniform(2, 3))  # Reduced delay

            except Exception as e:
                logging.warning(f"Failed to navigate to next page: {e}")
                break

    except Exception as e:
        logging.error(f"Scraper failed: {e}")
    finally:
        # Clean up
        if driver:
            try:
                driver.quit()
            except:
                pass

        # Create final summary files
        try:
            with open(REALTIME_FILE, 'r', encoding='utf-8') as f:
                final_jobs = json.load(f)

            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            final_filename = f"stepstone_jobs_final_{timestamp}.json"

            with open(final_filename, "w", encoding="utf-8") as f:
                json.dump(final_jobs, f, indent=4, ensure_ascii=False)

            with open("stepstone_jobs.json", "w", encoding="utf-8") as f:
                json.dump(final_jobs, f, indent=4, ensure_ascii=False)

            logging.info("SCRAPING COMPLETED!")
            logging.info(f"Total jobs scraped: {len(final_jobs)}")
            logging.info("Files saved:")
            logging.info(f"   - Real-time file: {REALTIME_FILE}")
            logging.info(f"   - Final file: {final_filename}")
            logging.info(f"   - Standard file: stepstone_jobs.json")

        except Exception as e:
            logging.error(f"Failed to create final files: {e}")


if __name__ == "__main__":
    scrape_stepstone()