from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import json
import time
import random
import logging
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass
import mysql.connector
from mysql.connector import Error
import re
from urllib.parse import urljoin

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('stepstone_selenium_scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


@dataclass
class JobListing:
    title: str
    company: str
    location: str
    listing_age: str
    job_url: str
    listing_id: str
    description: str = ""


class StepstoneSeleniumScraper:
    def __init__(self, use_database=False, db_config=None, headless=True):
        """
        Initialize the Stepstone Selenium scraper

        Args:
            use_database (bool): Whether to store data in database
            db_config (dict): Database configuration if use_database is True
            headless (bool): Whether to run browser in headless mode
        """
        self.base_url = "https://www.stepstone.de"
        self.use_database = use_database
        self.db_config = db_config
        self.scraped_jobs = []
        self.driver = None
        self.headless = headless

        self.setup_driver()

        if self.use_database and self.db_config:
            self.setup_database()

    def setup_driver(self):
        """Setup Chrome WebDriver with anti-detection measures"""
        try:
            chrome_options = Options()

            if self.headless:
                chrome_options.add_argument("--headless")

            # Anti-detection arguments
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            chrome_options.add_argument("--disable-extensions")
            chrome_options.add_argument("--disable-plugins")
            chrome_options.add_argument("--disable-images")
            chrome_options.add_argument("--disable-javascript")  # Remove this if site needs JS

            # Set window size
            chrome_options.add_argument("--window-size=1920,1080")

            # User agent
            chrome_options.add_argument(
                "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

            # Create driver
            self.driver = webdriver.Chrome(options=chrome_options)

            # Execute script to remove webdriver property
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

            # Set timeouts
            self.driver.implicitly_wait(10)
            self.driver.set_page_load_timeout(60)

            logger.info("Chrome WebDriver initialized successfully")

        except Exception as e:
            logger.error(f"Error setting up WebDriver: {e}")
            raise

    def setup_database(self):
        """Setup MariaDB database and create tables if they don't exist"""
        try:
            self.db_connection = mysql.connector.connect(**self.db_config)
            cursor = self.db_connection.cursor()

            create_table_query = """
                                 CREATE TABLE IF NOT EXISTS job_listings \
                                 ( \
                                     id \
                                     INT \
                                     AUTO_INCREMENT \
                                     PRIMARY \
                                     KEY, \
                                     listing_id \
                                     VARCHAR \
                                 ( \
                                     255 \
                                 ) UNIQUE,
                                     title VARCHAR \
                                 ( \
                                     500 \
                                 ),
                                     company VARCHAR \
                                 ( \
                                     255 \
                                 ),
                                     location VARCHAR \
                                 ( \
                                     255 \
                                 ),
                                     listing_age VARCHAR \
                                 ( \
                                     100 \
                                 ),
                                     job_url TEXT,
                                     description TEXT,
                                     scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                                     INDEX idx_listing_id \
                                 ( \
                                     listing_id \
                                 ),
                                     INDEX idx_company \
                                 ( \
                                     company \
                                 ),
                                     INDEX idx_location \
                                 ( \
                                     location \
                                 )
                                     ) \
                                 """
            cursor.execute(create_table_query)
            self.db_connection.commit()
            cursor.close()
            logger.info("Database setup completed")

        except Error as e:
            logger.error(f"Error setting up database: {e}")
            raise

    def get_page(self, url: str) -> bool:
        """Navigate to a page and wait for it to load"""
        try:
            logger.info(f"Navigating to: {url}")

            # Random delay
            time.sleep(random.uniform(2, 5))

            self.driver.get(url)

            # Wait for page to load
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            # Check if we got blocked
            page_source = self.driver.page_source.lower()
            if "captcha" in page_source or "blocked" in page_source or "bot" in page_source:
                logger.warning("Detected potential captcha/block page")
                return False

            logger.info("Page loaded successfully")
            return True

        except TimeoutException:
            logger.error(f"Timeout loading page: {url}")
            return False
        except Exception as e:
            logger.error(f"Error loading page {url}: {e}")
            return False

    def extract_listing_id(self, url: str) -> str:
        """Extract listing ID from job URL"""
        try:
            patterns = [
                r'/(\d+)/?$',
                r'jobId=(\d+)',
                r'/job-(\d+)-',
            ]

            for pattern in patterns:
                match = re.search(pattern, url)
                if match:
                    return match.group(1)

            return f"selenium_{int(time.time())}"

        except Exception as e:
            logger.warning(f"Could not extract listing ID from {url}: {e}")
            return f"selenium_{int(time.time())}"

    def extract_search_results(self) -> List[JobListing]:
        """Extract job listings from current search results page"""
        jobs = []

        try:
            # Wait for job listings to load
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "article, .job-element, [data-testid*='job']"))
            )

            # Try different selectors for job elements
            job_selectors = [
                'article[data-testid*="job"]',
                'article.job-item',
                '.job-element',
                '[data-testid="job-card"]',
                'article'
            ]

            job_elements = []
            for selector in job_selectors:
                try:
                    job_elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if job_elements and len(job_elements) > 2:  # More than just header elements
                        logger.info(f"Found {len(job_elements)} job elements using selector: {selector}")
                        break
                except:
                    continue

            if not job_elements:
                logger.warning("No job elements found with any selector")
                return jobs

            for i, element in enumerate(job_elements):
                try:
                    job = self.extract_job_from_element(element)
                    if job:
                        jobs.append(job)
                        logger.info(f"Extracted job {i + 1}: {job.title}")
                except Exception as e:
                    logger.warning(f"Error extracting job from element {i}: {e}")
                    continue

        except TimeoutException:
            logger.error("Timeout waiting for job listings to load")
        except Exception as e:
            logger.error(f"Error extracting search results: {e}")

        return jobs

    def extract_job_from_element(self, element) -> Optional[JobListing]:
        """Extract job information from a single job element"""
        try:
            # Extract title and URL
            title_selectors = [
                'h2 a', 'h3 a', '.job-title a', '[data-testid*="title"] a',
                'a[data-testid*="title"]', '.jobsearch-SerpJobCard-title a'
            ]

            title = "N/A"
            job_url = ""

            for selector in title_selectors:
                try:
                    title_element = element.find_element(By.CSS_SELECTOR, selector)
                    title = title_element.text.strip()
                    job_url = title_element.get_attribute('href') or ""
                    if title and job_url:
                        break
                except:
                    continue

            if not title or title == "N/A":
                # Try without link
                for selector in ['h2', 'h3', '.job-title', '[data-testid*="title"]']:
                    try:
                        title_element = element.find_element(By.CSS_SELECTOR, selector)
                        title = title_element.text.strip()
                        if title:
                            break
                    except:
                        continue

            # Extract company
            company_selectors = [
                '.company-name', '[data-testid*="company"]', '.jobsearch-SerpJobCard-subtitle',
                '.company', 'span[data-testid*="company"]'
            ]

            company = "N/A"
            for selector in company_selectors:
                try:
                    company_element = element.find_element(By.CSS_SELECTOR, selector)
                    company = company_element.text.strip()
                    if company:
                        break
                except:
                    continue

            # Extract location
            location_selectors = [
                '.location', '[data-testid*="location"]', '.jobsearch-SerpJobCard-formattedLocation',
                '.job-location', 'span[data-testid*="location"]'
            ]

            location = "N/A"
            for selector in location_selectors:
                try:
                    location_element = element.find_element(By.CSS_SELECTOR, selector)
                    location = location_element.text.strip()
                    if location:
                        break
                except:
                    continue

            # Extract listing age
            age_selectors = [
                '.listing-age', '[data-testid*="age"]', '.job-age',
                'time', '.date-posted'
            ]

            listing_age = "N/A"
            for selector in age_selectors:
                try:
                    age_element = element.find_element(By.CSS_SELECTOR, selector)
                    listing_age = age_element.text.strip()
                    if listing_age:
                        break
                except:
                    continue

            # Generate listing ID
            listing_id = self.extract_listing_id(
                job_url) if job_url else f"sel_{int(time.time())}_{random.randint(1000, 9999)}"

            if title == "N/A" and company == "N/A":
                return None

            job = JobListing(
                title=title,
                company=company,
                location=location,
                listing_age=listing_age,
                job_url=job_url,
                listing_id=listing_id
            )

            return job

        except Exception as e:
            logger.error(f"Error extracting job from element: {e}")
            return None

    def extract_job_description(self, job_url: str) -> str:
        """Extract full job description from individual job page"""
        if not job_url:
            return "N/A"

        try:
            if not self.get_page(job_url):
                return "N/A"

            description_selectors = [
                '.job-description', '[data-testid*="description"]',
                '.jobsearch-jobDescriptionText', '.job-content',
                '#job-description', '.description-content'
            ]

            for selector in description_selectors:
                try:
                    desc_element = self.driver.find_element(By.CSS_SELECTOR, selector)
                    description = desc_element.text.strip()
                    if description and len(description) > 50:
                        return description
                except:
                    continue

            return "N/A"

        except Exception as e:
            logger.error(f"Error extracting description from {job_url}: {e}")
            return "N/A"

    def save_to_json(self, jobs: List[JobListing], filename: str = None):
        """Save jobs to JSON file"""
        if not filename:
            filename = f"stepstone_selenium_jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        jobs_data = []
        for job in jobs:
            jobs_data.append({
                'title': job.title,
                'company': job.company,
                'location': job.location,
                'listing_age': job.listing_age,
                'job_url': job.job_url,
                'listing_id': job.listing_id,
                'description': job.description
            })

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(jobs_data, f, ensure_ascii=False, indent=2)

        logger.info(f"Saved {len(jobs)} jobs to {filename}")

    def scrape_jobs(self, search_url: str, max_pages: int = 5, extract_descriptions: bool = False):
        """Main scraping function"""
        logger.info(f"Starting Selenium scraping from: {search_url}")

        if not self.get_page(search_url):
            logger.error("Failed to load initial search page")
            return []

        page_num = 1

        while page_num <= max_pages:
            logger.info(f"Scraping page {page_num}")

            # Extract jobs from current page
            page_jobs = self.extract_search_results()
            logger.info(f"Found {len(page_jobs)} jobs on page {page_num}")

            if not page_jobs:
                logger.warning("No jobs found on this page")
                break

            # Extract descriptions if requested
            if extract_descriptions:
                for i, job in enumerate(page_jobs):
                    logger.info(f"Extracting description for job {i + 1}/{len(page_jobs)}")
                    job.description = self.extract_job_description(job.job_url)

            self.scraped_jobs.extend(page_jobs)

            # Try to find and click next page
            next_found = False
            next_selectors = [
                'a[data-testid*="next"]',
                '.pagination-next',
                'a[aria-label*="Next"]',
                '.pager-next a',
                'a[title*="next"]'
            ]

            for selector in next_selectors:
                try:
                    next_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if next_button.is_enabled():
                        self.driver.execute_script("arguments[0].click();", next_button)
                        time.sleep(random.uniform(3, 6))
                        next_found = True
                        break
                except:
                    continue

            if not next_found:
                logger.info("No more pages found")
                break

            page_num += 1

        logger.info(f"Scraping completed. Total jobs found: {len(self.scraped_jobs)}")

        # Save results
        if self.scraped_jobs:
            self.save_to_json(self.scraped_jobs)

        return self.scraped_jobs

    def close(self):
        """Clean up resources"""
        if self.driver:
            self.driver.quit()
        if self.use_database and hasattr(self, 'db_connection'):
            self.db_connection.close()


def main():
    """Example usage of the Selenium scraper"""

    # Example search URL
    search_url = "https://www.stepstone.de/jobs/programmierer-in/in-d%C3%BCsseldorf?radius=100&cityId=426920&searchOrigin=Homepage_top-search&whereType=autosuggest&q=Programmierer%2Fin"

    scraper = None
    try:
        # Initialize scraper (set headless=False to see browser)
        scraper = StepstoneSeleniumScraper(use_database=False, headless=True)

        # Start scraping
        jobs = scraper.scrape_jobs(
            search_url=search_url,
            max_pages=3,
            extract_descriptions=False  # Start with False for testing
        )

        print(f"Successfully scraped {len(jobs)} jobs!")

        # Print first few jobs for verification
        for i, job in enumerate(jobs[:3]):
            print(f"\nJob {i + 1}:")
            print(f"  Title: {job.title}")
            print(f"  Company: {job.company}")
            print(f"  Location: {job.location}")
            print(f"  Age: {job.listing_age}")
            print(f"  URL: {job.job_url}")

    except Exception as e:
        logger.error(f"Error in main: {e}")
    finally:
        if scraper:
            scraper.close()


if __name__ == "__main__":
    main()