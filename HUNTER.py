# simple_email_hunter.py - Simplified email finder
import pandas as pd
import re
import time
import random
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import quote_plus
import urllib3
import socket
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class SimpleEmailHunter:
    def __init__(self, max_workers=2):
        self.max_workers = max_workers

        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
        ]

        # Email patterns for extraction
        self.email_patterns = [
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
            r'[A-Za-z0-9._%+-]+\s*@\s*[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
            r'mailto:\s*[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
            r'Email:\s*[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
        ]

    def create_session(self):
        """Create HTTP session"""
        session = requests.Session()
        session.headers.update({
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Connection': 'keep-alive',
        })
        session.verify = False
        return session

    def create_driver(self):
        """Create Chrome driver"""
        options = Options()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument(f"--user-agent={random.choice(self.user_agents)}")
        options.add_argument("--headless")  # Run headless

        try:
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
            driver.set_page_load_timeout(20)
            driver.implicitly_wait(5)
            return driver
        except Exception as e:
            logger.error(f"Failed to create driver: {e}")
            return None

    def extract_emails_from_text(self, text):
        """Extract and validate emails from text"""
        all_emails = set()

        for pattern in self.email_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                # Clean email
                email = match.lower()
                email = re.sub(r'mailto:\s*', '', email)
                email = re.sub(r'email:\s*', '', email)
                email = re.sub(r'\s+', '', email)

                # Basic validation
                if '@' in email and '.' in email.split('@')[1]:
                    domain = email.split('@')[1]
                    # Filter out fake domains
                    skip_domains = ['example.com', 'domain.com', 'test.com', 'sample.com']
                    if not any(skip in domain for skip in skip_domains):
                        if len(email.split('@')[0]) > 1 and len(domain.split('.')[0]) > 1:
                            all_emails.add(email)

        return list(all_emails)

    def generate_email_patterns(self, name, affiliation):
        """Generate possible email patterns"""
        name_parts = name.strip().split()
        if len(name_parts) < 2:
            return []

        first_name = name_parts[0].lower()
        last_name = name_parts[-1].lower()

        # Parse affiliation for domain suggestions
        domain_suggestions = set()
        clean_affiliation = re.sub(r'[^\w\s]', '', affiliation.lower())
        clean_affiliation = clean_affiliation.replace('university', '').replace('college', '').strip()
        words = clean_affiliation.split()

        common_tlds = ['com', 'org', 'edu', 'gov', 'ac.uk']

        if words:
            for tld in common_tlds:
                domain_suggestions.add(f"{words[0]}.{tld}")
                if len(words) > 1:
                    domain_suggestions.add(f"{words[0]}{words[1]}.{tld}")

        # Generate email patterns
        name_formats = [
            f"{first_name}.{last_name}",
            f"{first_name}{last_name}",
            f"{first_name[0]}{last_name}",
            f"{first_name}.{last_name[0]}",
        ]

        email_patterns = []
        for name_format in name_formats:
            for domain in domain_suggestions:
                email_patterns.append(f"{name_format}@{domain}")

        return list(set(email_patterns))[:15]  # Limit patterns

    def search_google(self, name, affiliation):
        """Search Google for emails"""
        driver = self.create_driver()
        if not driver:
            return []

        all_emails = set()

        search_queries = [
            f'"{name}" email "{affiliation}"',
            f'"{name}" "{affiliation}" contact',
            f'"{name}" "{affiliation}" gmail',
            f'"{name}" "{affiliation}" directory',
        ]

        try:
            for query in search_queries[:3]:  # Limit to 3 queries
                search_url = f"https://www.google.com/search?q={quote_plus(query)}&num=10"
                driver.get(search_url)

                WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))

                emails = self.extract_emails_from_text(driver.page_source)
                all_emails.update(emails)

                time.sleep(random.uniform(2, 4))  # Simple delay

        except Exception as e:
            logger.error(f"Google search error: {e}")
        finally:
            driver.quit()

        return list(all_emails)

    def search_academic_platforms(self, name, affiliation):
        """Search academic platforms"""
        session = self.create_session()
        all_emails = set()

        platforms = [
            f"https://www.researchgate.net/search/researcher?q={quote_plus(f'{name} {affiliation}')}",
            f"https://www.academia.edu/search?q={quote_plus(f'{name} {affiliation}')}",
        ]

        for url in platforms:
            try:
                response = session.get(url, timeout=15)
                if response.status_code == 200:
                    emails = self.extract_emails_from_text(response.text)
                    all_emails.update(emails)
                time.sleep(2)
            except Exception as e:
                logger.error(f"Academic platform error: {e}")

        session.close()
        return list(all_emails)

    def verify_email_domain(self, email):
        """Basic domain verification"""
        try:
            domain = email.split('@')[1]
            socket.gethostbyname(domain)
            return True
        except:
            return False

    def hunt_person(self, person_data):
        """Hunt emails for one person"""
        idx, name, affiliation = person_data
        logger.info(f"Hunting emails for: {name}")

        all_emails = set()

        try:
            # Strategy 1: Google search
            google_emails = self.search_google(name, affiliation)
            all_emails.update(google_emails)

            # Strategy 2: Academic platforms
            academic_emails = self.search_academic_platforms(name, affiliation)
            all_emails.update(academic_emails)

            # Strategy 3: Generate patterns and verify
            generated_patterns = self.generate_email_patterns(name, affiliation)
            for pattern in generated_patterns:
                if self.verify_email_domain(pattern):
                    all_emails.add(pattern)

            # Filter relevant emails
            relevant_emails = []
            name_parts = name.lower().split()

            for email in all_emails:
                email_user = email.split('@')[0].lower()

                # Check if email contains name parts
                if len(name_parts) >= 2:
                    if (name_parts[0] in email_user and name_parts[-1] in email_user):
                        relevant_emails.append(email)

            # Sort by relevance and pick primary
            if relevant_emails:
                primary_email = relevant_emails[0]
                logger.info(f"Found primary email for {name}: {primary_email}")
                return (idx, primary_email, relevant_emails, len(relevant_emails))
            else:
                logger.info(f"No emails found for {name}")
                return (idx, None, [], 0)

        except Exception as e:
            logger.error(f"Error hunting {name}: {e}")
            return (idx, None, [], 0)

    def hunt_emails(self, people_data):
        """Hunt emails for multiple people"""
        results = {}
        total_people = len(people_data)
        logger.info(f"Starting email hunt for {total_people} people")

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(self.hunt_person, person): person for person in people_data}

            completed = 0
            successful = 0

            for future in as_completed(futures):
                try:
                    idx, email, all_emails, count = future.result()
                    results[idx] = (email, all_emails, count)
                    completed += 1

                    person_name = futures[future][1]
                    if email:
                        successful += 1
                        logger.info(f"✅ [{completed}/{total_people}] {person_name}: {email}")
                    else:
                        logger.info(f"❌ [{completed}/{total_people}] {person_name}: No emails")

                except Exception as e:
                    person = futures[future]
                    results[person[0]] = (None, [], 0)
                    completed += 1
                    logger.error(f"Error for {person[1]}: {e}")

        logger.info(f"Hunt complete: {successful}/{total_people} successful")
        return results


def main():
    # Load Excel file
    excel_path = 'C:\PY PROJECTS\STEPSON/frontier.xlsx' # Update this path

    try:
        df = pd.read_excel(excel_path)
        df.columns = [col.strip() for col in df.columns]
        logger.info(f"Loaded {len(df)} records from Excel")
    except Exception as e:
        logger.error(f"Error loading Excel file: {e}")
        return

    # Check required columns
    required_cols = ['Primary Email', 'Name', 'Affiliation']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        logger.error(f"Missing required columns: {missing_cols}")
        return

    # Find people missing emails
    df_missing = df[df['Primary Email'].isna() | (df['Primary Email'] == '')]
    logger.info(f"People missing emails: {len(df_missing)}")

    if len(df_missing) == 0:
        logger.info("All people already have emails!")
        return

    # Prepare data for hunting
    people = [(idx, row['Name'], row['Affiliation']) for idx, row in df_missing.iterrows()]

    # Initialize hunter
    hunter = SimpleEmailHunter(max_workers=2)

    try:
        # Start hunting
        results = hunter.hunt_emails(people)

        # Update DataFrame
        emails_found = 0

        for idx, (email, all_emails, count) in results.items():
            if email:
                df.at[idx, 'Primary Email'] = email
                emails_found += 1

            # Add additional columns if they don't exist
            if 'All Emails Found' not in df.columns:
                df['All Emails Found'] = None
            if 'Email Count' not in df.columns:
                df['Email Count'] = None

            df.at[idx, 'All Emails Found'] = ' | '.join(all_emails) if all_emails else ''
            df.at[idx, 'Email Count'] = count

        # Save results
        output_file = "email_hunt_results.xlsx"
        df.to_excel(output_file, index=False)

        logger.info(f"Results saved to: {output_file}")
        logger.info(f"Primary emails found: {emails_found}/{len(people)}")

    except Exception as e:
        logger.error(f"Unexpected error: {e}")


if __name__ == "__main__":
    main()