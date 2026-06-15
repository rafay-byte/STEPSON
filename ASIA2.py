import time
import pandas as pd
import requests
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
import logging
from urllib.parse import urljoin, urlparse
from pathlib import Path
import re

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class SSGVehicleScraper:
    def __init__(self, headless=False, sample_only=False):
        self.driver = None
        self.vehicle_data = []
        self.base_url = "https://www.ssg.asia"
        self.catalog_base = "https://catalogs.ssg.asia"
        self.sample_only = sample_only
        self.images_dir = "vehicle_images"
        self.logged_in = False

        # Login credentials
        self.username = "alirazaabbasi785@gmail.com"
        self.password = "123abcDEF"

        self.setup_driver(headless)
        self.setup_directories()

    def setup_driver(self, headless):
        """Setup Chrome WebDriver with optimized options"""
        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless')

        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-logging"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        chrome_options.add_argument('--window-size=1920,1080')

        # Add preferences for automatic downloads
        prefs = {
            "profile.default_content_settings.popups": 0,
            "profile.default_content_setting_values.automatic_downloads": 1,
        }
        chrome_options.add_experimental_option("prefs", prefs)

        try:
            # Use WebDriver Manager to automatically handle ChromeDriver
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.set_page_load_timeout(60)
            self.driver.implicitly_wait(10)
            logger.info("✅ Chrome driver initialized successfully")
        except Exception as e:
            logger.error(f"❌ Failed to initialize Chrome driver: {e}")
            raise

    def setup_directories(self):
        """Create necessary directories for image storage"""
        Path(self.images_dir).mkdir(exist_ok=True)
        logger.info(f"📁 Created images directory: {self.images_dir}")

    def wait_for_page_load(self, timeout=30):
        """Wait for page to fully load"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda driver: driver.execute_script("return document.readyState") == "complete"
            )
            time.sleep(2)
        except TimeoutException:
            logger.warning("⚠️ Page load timeout, continuing...")

    def login_to_ssg(self):
        """Login to SSG website using the working login logic"""
        try:
            logger.info("🌐 Opening website...")
            self.driver.get(self.base_url)
            self.driver.maximize_window()

            wait = WebDriverWait(self.driver, 20)

            logger.info("🔍 Looking for Enter button...")
            enter_button = wait.until(EC.element_to_be_clickable((By.LINK_TEXT, "Enter")))
            self.driver.execute_script("arguments[0].click();", enter_button)
            logger.info("✅ Clicked Enter button")

            # Wait a moment for the login form to appear
            time.sleep(2)

            logger.info("🔍 Looking for login form...")

            # Wait for the username field to be present and visible
            username_field = wait.until(EC.visibility_of_element_located((By.NAME, "userlogin")))
            password_field = wait.until(EC.visibility_of_element_located((By.NAME, "userpassword")))

            logger.info("✅ Found login form fields")

            logger.info("📝 Filling login credentials...")

            # Clear and fill username field
            username_field.clear()
            username_field.send_keys(self.username)
            logger.info(f"✅ Entered username: {self.username}")

            # Clear and fill password field
            password_field.clear()
            password_field.send_keys(self.password)
            logger.info("✅ Entered password")

            # Small delay to ensure fields are filled
            time.sleep(1)

            logger.info("🔐 Submitting login...")

            # Find and click the login button
            login_button = wait.until(
                EC.element_to_be_clickable((By.XPATH, "//input[@name='login' and @value='Enter']")))
            self.driver.execute_script("arguments[0].click();", login_button)

            logger.info("✅ Login submitted successfully!")

            # Wait to see the result
            time.sleep(5)

            # Check if login was successful
            current_url = self.driver.current_url
            logger.info(f"📍 Current URL: {current_url}")

            # Look for signs of successful login
            page_source = self.driver.page_source.lower()

            if "welcome" in page_source or "dashboard" in page_source or "logout" in page_source:
                logger.info("🎉 Login appears successful!")
                self.logged_in = True
                return True
            elif "login" in page_source and "password" in page_source:
                logger.warning("⚠️ Still on login page - check credentials")

                # Check for error messages
                try:
                    error_elements = self.driver.find_elements(By.XPATH,
                                                               "//*[contains(text(), 'error') or contains(text(), 'invalid') or contains(text(), 'incorrect')]")
                    if error_elements:
                        logger.warning("❌ Error messages found:")
                        for elem in error_elements:
                            if elem.is_displayed():
                                logger.warning(f"   - {elem.text}")
                except:
                    pass
                return False
            else:
                logger.info("✅ Redirected from login page - likely successful")
                self.logged_in = True
                return True

            logger.info(f"Title: {self.driver.title}")
            logger.info(f"URL: {self.driver.current_url}")

        except Exception as e:
            logger.error(f"❌ Login error: {e}")
            import traceback
            traceback.print_exc()
            return False

    def ensure_logged_in(self):
        """Ensure user is logged in before scraping"""
        if not self.logged_in:
            success = self.login_to_ssg()
            if not success:
                logger.warning("⚠️ Proceeding without login - some data may not be accessible")
        return self.logged_in

    def get_all_brands(self):
        """Extract all vehicle brands from the parts catalog - FIXED VERSION"""
        try:
            logger.info("🔍 Getting all vehicle brands...")

            # Ensure we're logged in
            self.ensure_logged_in()

            # Go to parts catalog page
            catalog_url = f"{self.base_url}/parts-catalogs/"
            logger.info(f"🌐 Going to catalog URL: {catalog_url}")
            self.driver.get(catalog_url)
            self.wait_for_page_load()

            brands = []

            # FIXED: More specific selectors for the brand links based on the screenshot
            brand_selectors = [
                # Try direct links first
                "//a[contains(@href, 'catalogs.ssg.asia') and text()]",
                # Try all links that look like brand names
                "//a[text() and string-length(text()) > 2 and string-length(text()) < 20]",
                # Try table cell links
                "//td//a[text()]",
                # Try div links
                "//div//a[text()]"
            ]

            # First, let's debug what's on the page
            logger.info("🔍 Analyzing page structure...")
            try:
                page_title = self.driver.title
                logger.info(f"Page title: {page_title}")

                # Check if we're actually on the right page
                if "catalog" not in page_title.lower():
                    logger.warning("⚠️ May not be on the correct catalog page")

                # Find all links and log them for debugging
                all_links = self.driver.find_elements(By.TAG_NAME, "a")
                logger.info(f"Found {len(all_links)} total links on page")

                # Check for brand-like links
                potential_brands = []
                for link in all_links[:20]:  # Check first 20 links
                    try:
                        text = link.text.strip()
                        href = link.get_attribute('href')
                        if text and href:
                            logger.info(f"Link: '{text}' -> {href}")
                            if 'catalogs.ssg.asia' in href or any(
                                    brand in text.lower() for brand in ['toyota', 'honda', 'bmw', 'ford', 'nissan']):
                                potential_brands.append((text, href))
                    except:
                        continue

                logger.info(f"Found {len(potential_brands)} potential brand links")

            except Exception as e:
                logger.error(f"Error in page analysis: {e}")

            # Try each selector strategy
            for i, selector in enumerate(brand_selectors):
                try:
                    logger.info(f"🔍 Trying selector {i + 1}: {selector}")
                    elements = self.driver.find_elements(By.XPATH, selector)
                    logger.info(f"Found {len(elements)} elements with this selector")

                    for element in elements:
                        try:
                            text = element.text.strip()
                            href = element.get_attribute('href')

                            if not text or not href:
                                continue

                            # Filter for valid brand links
                            if (len(text) >= 2 and len(text) <= 30 and
                                    not text.lower() in ['home', 'back', 'login', 'logout', 'search', 'about',
                                                         'contact'] and
                                    href and ('catalogs.ssg.asia' in href or self.is_brand_like(text))):

                                brand_name = text.upper()

                                # Avoid duplicates
                                if not any(b['name'] == brand_name for b in brands):
                                    brands.append({
                                        'name': brand_name,
                                        'url': href
                                    })
                                    logger.info(f"✅ Added brand: {brand_name} -> {href}")

                        except Exception as e:
                            continue

                    if brands:
                        logger.info(f"✅ Found brands with selector {i + 1}")
                        break

                except Exception as e:
                    logger.error(f"Error with selector {selector}: {e}")
                    continue

            # If still no brands found, try a more aggressive approach
            if not brands:
                logger.warning("⚠️ No brands found with standard selectors, trying aggressive approach...")
                try:
                    # Get all text content and look for brand patterns
                    page_text = self.driver.page_source

                    # Known car brands to look for
                    known_brands = [
                        'ACURA', 'ALFA ROMEO', 'AUDI', 'BMW', 'CADILLAC', 'CHEVROLET', 'CHRYSLER',
                        'DACIA', 'DAEWOO', 'DODGE', 'FIAT', 'FORD', 'GMC', 'HONDA', 'HYUNDAI',
                        'INFINITI', 'ISUZU', 'JAGUAR', 'JEEP', 'KIA', 'LADA', 'LAND ROVER',
                        'LEXUS', 'MAZDA', 'MERCEDES', 'MITSUBISHI', 'NISSAN', 'OPEL', 'PEUGEOT',
                        'RENAULT', 'SAAB', 'SEAT', 'SKODA', 'SUBARU', 'TOYOTA', 'VOLKSWAGEN', 'VOLVO'
                    ]

                    for brand in known_brands:
                        if brand.lower() in page_text.lower():
                            # Try to find a link for this brand
                            try:
                                brand_link = self.driver.find_element(By.XPATH,
                                                                      f"//a[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{brand.lower()}')]")
                                href = brand_link.get_attribute('href')
                                if href:
                                    brands.append({
                                        'name': brand,
                                        'url': href
                                    })
                                    logger.info(f"✅ Found brand via text search: {brand}")
                            except:
                                continue

                except Exception as e:
                    logger.error(f"Error in aggressive brand search: {e}")

            # If we still have no brands, create some test URLs
            if not brands:
                logger.warning("⚠️ No brands found, creating test URLs for common brands...")
                test_brands = ['TOYOTA', 'HONDA', 'NISSAN', 'BMW', 'MERCEDES']
                for brand in test_brands:
                    brands.append({
                        'name': brand,
                        'url': f"{self.catalog_base}/{brand.lower()}/"
                    })

            logger.info(f"✅ Final result: Found {len(brands)} brands")
            for brand in brands:
                logger.info(f"  - {brand['name']}: {brand['url']}")

            return brands

        except Exception as e:
            logger.error(f"❌ Error getting brands: {e}")
            import traceback
            traceback.print_exc()
            return []

    def is_brand_like(self, text):
        """Check if text looks like a car brand name"""
        text = text.upper()
        brand_indicators = [
            'TOYOTA', 'HONDA', 'NISSAN', 'BMW', 'MERCEDES', 'AUDI', 'VOLKSWAGEN',
            'FORD', 'CHEVROLET', 'HYUNDAI', 'KIA', 'MAZDA', 'SUBARU', 'LEXUS',
            'INFINITI', 'ACURA', 'CADILLAC', 'BUICK', 'GMC', 'JEEP', 'DODGE',
            'CHRYSLER', 'RAM', 'VOLVO', 'SAAB', 'PEUGEOT', 'RENAULT', 'CITROEN',
            'FIAT', 'ALFA ROMEO', 'LANCIA', 'SKODA', 'SEAT', 'OPEL', 'VAUXHALL'
        ]
        return any(brand in text for brand in brand_indicators)

    def extract_brand_from_url(self, url):
        """Extract brand name from catalog URL"""
        try:
            # Extract brand from URL like https://catalogs.ssg.asia/toyota/
            parts = url.split('/')
            for part in parts:
                if part and part not in ['https:', 'http:', 'catalogs.ssg.asia', 'www.ssg.asia', '']:
                    return part.upper()
        except:
            pass
        return None

    def get_brand_models(self, brand_url, brand_name):
        """Get all models for a specific brand"""
        try:
            logger.info(f"🔍 Getting models for {brand_name}...")

            # Ensure we're logged in
            self.ensure_logged_in()

            self.driver.get(brand_url)
            self.wait_for_page_load()

            models = []

            # Look for model links
            model_selectors = [
                "//a[contains(@href, 'catalogs.ssg.asia')]",
                "//div[contains(@class, 'model')]//a",
                "//table//a[text()]",
                "//ul//li//a[text()]",
                "//td//a[text()]"
            ]

            for selector in model_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        try:
                            text = element.text.strip()
                            href = element.get_attribute('href')

                            if (text and href and
                                    len(text) > 2 and len(text) < 50 and
                                    'catalogs.ssg.asia' in href and
                                    brand_name.lower() in href.lower() and
                                    text not in [m['name'] for m in models] and
                                    not text.lower() in ['home', 'back', 'login', 'logout']):
                                models.append({
                                    'name': text,
                                    'url': href,
                                    'brand': brand_name
                                })

                        except Exception:
                            continue

                    if models:
                        break

                except Exception as e:
                    continue

            # Remove duplicates and limit if sample_only
            unique_models = []
            seen = set()
            for model in models:
                if model['name'] not in seen:
                    unique_models.append(model)
                    seen.add(model['name'])

                    if self.sample_only and len(unique_models) >= 2:
                        break

            logger.info(f"✅ Found {len(unique_models)} models for {brand_name}")
            return unique_models

        except Exception as e:
            logger.error(f"❌ Error getting models for {brand_name}: {e}")
            return []

    def get_model_variants(self, model_url, model_name, brand_name):
        """Get all variants for a specific model"""
        try:
            logger.info(f"🔍 Getting variants for {model_name}...")

            # Ensure we're logged in
            self.ensure_logged_in()

            self.driver.get(model_url)
            self.wait_for_page_load()

            variants = []

            # Try to find variants in table format
            try:
                rows = self.driver.find_elements(By.XPATH, "//table//tr[position()>1]")
                for row in rows:
                    try:
                        cells = row.find_elements(By.TAG_NAME, "td")
                        if len(cells) >= 3:  # Minimum columns expected

                            # Look for Select button/link
                            select_element = None
                            try:
                                select_element = row.find_element(By.XPATH,
                                                                  ".//input[@value='Select'] | .//a[contains(text(), 'Select')] | .//button[contains(text(), 'Select')]")
                            except:
                                pass

                            if select_element:
                                # Extract basic info from table cells
                                year = self.extract_text_from_cells(cells, ['year', 'model'])
                                engine = self.extract_text_from_cells(cells, ['engine', 'motor'])
                                body_type = self.extract_text_from_cells(cells, ['body', 'type'])

                                variant_name = f"{model_name} {year}".strip()

                                variants.append({
                                    'name': variant_name,
                                    'model_name': model_name,
                                    'brand': brand_name,
                                    'year': year,
                                    'engine': engine,
                                    'body_type': body_type,
                                    'select_element': select_element,
                                    'row_data': [cell.text.strip() for cell in cells]
                                })

                                if self.sample_only and len(variants) >= 1:
                                    break

                    except Exception as e:
                        continue

            except Exception as e:
                logger.error(f"Error parsing variants table: {e}")

            if not variants:
                # Fallback: treat the model page as a single variant
                variants.append({
                    'name': model_name,
                    'model_name': model_name,
                    'brand': brand_name,
                    'year': '',
                    'engine': '',
                    'body_type': '',
                    'select_element': None,
                    'row_data': []
                })

            logger.info(f"✅ Found {len(variants)} variants for {model_name}")
            return variants

        except Exception as e:
            logger.error(f"❌ Error getting variants for {model_name}: {e}")
            return []

    def extract_text_from_cells(self, cells, keywords):
        """Extract text from table cells that match keywords"""
        for cell in cells:
            text = cell.text.strip().lower()
            for keyword in keywords:
                if keyword in text:
                    return cell.text.strip()
        return ""

    def extract_vehicle_details(self, variant):
        """Extract detailed vehicle information"""
        try:
            logger.info(f"📊 Extracting details for {variant['name']}...")

            # Ensure we're logged in
            self.ensure_logged_in()

            # Click Select button if available
            if variant['select_element']:
                try:
                    self.driver.execute_script("arguments[0].click();", variant['select_element'])
                    time.sleep(3)
                    self.wait_for_page_load()
                except Exception as e:
                    logger.warning(f"Could not click Select button: {e}")

            # Extract all vehicle details
            vehicle_data = {
                'Car Name': variant['name'],
                'Year': variant.get('year', '') or self.extract_field(['year', 'model year', 'production year']),
                'Run': self.extract_field(['mileage', 'run', 'odometer', 'km', 'kilometers']),
                'Steering': self.extract_field(['steering', 'hand drive', 'lhd', 'rhd', 'left', 'right']),
                'Body Type': variant.get('body_type', '') or self.extract_field(
                    ['body', 'body type', 'style', 'sedan', 'suv', 'hatchback']),
                'Transmission Type': self.extract_field(['transmission', 'gearbox', 'auto', 'manual', 'automatic']),
                'Body Class': self.extract_field(['class', 'category', 'segment']),
                'Engine': variant.get('engine', '') or self.extract_field(
                    ['engine', 'motor', 'displacement', 'cc', 'liter']),
                'Engine Code': self.extract_field(['engine code', 'code', 'engine model']),
                'Production Period': self.extract_field(['production', 'period', 'years', 'manufactured']),
                'Car URL': self.driver.current_url,
                'Make URL': f"{self.catalog_base}/{variant['brand'].lower()}/",
                'Catalog Title': f"Catalog {variant['brand']} {variant['model_name']}",
                'Accessories': '',  # Will be filled by image extraction
                'Folder Name': self.sanitize_filename(variant['name']),
                'Large Images Only': '',  # Will be filled by image extraction
                'Category/Subfolder info': f"{variant['brand']} > {variant['model_name']} > {variant.get('body_type', 'Vehicle')}",
                'More Info extracted details': self.extract_specifications(),
                'All extra metadata': self.extract_metadata()
            }

            # Extract and download images
            self.extract_and_download_images(vehicle_data)

            logger.info(f"✅ Successfully extracted details for {variant['name']}")
            return vehicle_data

        except Exception as e:
            logger.error(f"❌ Error extracting details for {variant['name']}: {e}")
            return None

    def extract_field(self, keywords):
        """Extract field value using multiple keywords and selectors"""
        for keyword in keywords:
            # Try different XPath strategies
            selectors = [
                f"//td[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{keyword}')]/../td[2]",
                f"//th[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{keyword}')]/../td",
                f"//span[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{keyword}')]/following-sibling::*",
                f"//div[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{keyword}')]/following-sibling::*",
                f"//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{keyword}:')]"
            ]

            for selector in selectors:
                try:
                    element = self.driver.find_element(By.XPATH, selector)
                    text = element.text.strip()
                    if text and len(text) < 200:  # Reasonable length
                        return text
                except:
                    continue
        return ""

    def extract_specifications(self):
        """Extract additional specifications"""
        try:
            specs = []

            # Try to find specification tables
            spec_rows = self.driver.find_elements(By.XPATH, "//table//tr[td[2]]")

            for row in spec_rows[:10]:  # Limit to first 10 specs
                try:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if len(cells) >= 2:
                        key = cells[0].text.strip()
                        value = cells[1].text.strip()
                        if key and value and len(key) < 50 and len(value) < 100:
                            specs.append(f"{key}: {value}")
                except:
                    continue

            return "; ".join(specs)

        except Exception as e:
            return ""

    def extract_metadata(self):
        """Extract additional metadata"""
        try:
            metadata = []

            # Page title
            title = self.driver.title
            if title:
                metadata.append(f"Title: {title}")

            # Meta description
            try:
                desc_element = self.driver.find_element(By.XPATH, "//meta[@name='description']")
                description = desc_element.get_attribute('content')
                if description:
                    metadata.append(f"Description: {description[:100]}")
            except:
                pass

            # Current URL
            metadata.append(f"URL: {self.driver.current_url}")

            return "; ".join(metadata)

        except Exception as e:
            return ""

    def extract_and_download_images(self, vehicle_data):
        """Extract and download vehicle images"""
        try:
            folder_name = vehicle_data['Folder Name']
            vehicle_folder = Path(self.images_dir) / folder_name
            vehicle_folder.mkdir(exist_ok=True)

            image_urls = []
            downloaded_images = []

            # Look for image folders/links
            image_selectors = [
                "//a[contains(text(), 'Images') or contains(text(), 'Pictures') or contains(text(), 'Gallery')]",
                "//a[contains(@href, 'image') or contains(@href, 'photo') or contains(@href, 'gallery')]",
                "//img[@src and not(contains(@src, 'icon')) and not(contains(@src, 'logo'))]",
                "//a[contains(text(), 'Engine') or contains(text(), 'Parts') or contains(text(), 'Details')]"
            ]

            # Try to find and click on image sections
            for selector in image_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements[:5]:  # Limit to first 5 sections
                        try:
                            if element.tag_name == 'a':
                                # Click on image folder/section
                                self.driver.execute_script("arguments[0].click();", element)
                                time.sleep(2)

                                # Look for large images
                                img_elements = self.driver.find_elements(By.XPATH, "//img[@src]")
                                for img in img_elements:
                                    src = img.get_attribute('src')
                                    if src and self.is_large_image(src):
                                        if src not in image_urls:
                                            image_urls.append(src)

                                            # Download image
                                            downloaded_path = self.download_image(src, vehicle_folder)
                                            if downloaded_path:
                                                downloaded_images.append(downloaded_path)

                                # Go back
                                self.driver.back()
                                time.sleep(1)

                            elif element.tag_name == 'img':
                                src = element.get_attribute('src')
                                if src and self.is_large_image(src):
                                    if src not in image_urls:
                                        image_urls.append(src)
                                        downloaded_path = self.download_image(src, vehicle_folder)
                                        if downloaded_path:
                                            downloaded_images.append(downloaded_path)

                        except Exception as e:
                            continue

                    if image_urls:
                        break

                except Exception as e:
                    continue

            # Update vehicle data with image information
            vehicle_data['Accessories'] = ", ".join(image_urls[:10])  # Limit to 10 URLs
            vehicle_data['Large Images Only'] = str(vehicle_folder) if downloaded_images else ""

            logger.info(f"📸 Downloaded {len(downloaded_images)} images for {folder_name}")

        except Exception as e:
            logger.error(f"❌ Error downloading images: {e}")

    def is_large_image(self, url):
        """Check if image URL represents a large image"""
        url_lower = url.lower()
        return (any(keyword in url_lower for keyword in ['large', 'big', 'full', 'detail']) or
                any(ext in url_lower for ext in ['.jpg', '.jpeg', '.png', '.gif']) and
                not any(skip in url_lower for skip in ['thumb', 'small', 'icon', 'logo', 'btn', 'button']))

    def download_image(self, url, folder_path):
        """Download image from URL"""
        try:
            # Make URL absolute if it's relative
            if url.startswith('//'):
                url = 'https:' + url
            elif url.startswith('/'):
                url = self.base_url + url

            response = requests.get(url, stream=True, timeout=10)
            if response.status_code == 200:
                # Get filename from URL
                filename = os.path.basename(urlparse(url).path)
                if not filename or '.' not in filename:
                    filename = f"image_{hash(url) % 10000}.jpg"

                file_path = folder_path / filename

                with open(file_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)

                return str(file_path)

        except Exception as e:
            logger.error(f"Error downloading image {url}: {e}")

        return None

    def sanitize_filename(self, filename):
        """Sanitize filename for folder creation"""
        # Remove invalid characters
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        filename = filename.strip('. ')
        return filename[:100]  # Limit length

    def scrape_all_vehicles(self):
        """Main scraping function"""
        try:
            logger.info("🚀 Starting vehicle data scraping...")

            # First, attempt to login
            login_success = self.login_to_ssg()
            if not login_success:
                logger.warning("⚠️ Login failed, but continuing anyway...")

            # Get all brands
            brands = self.get_all_brands()
            if not brands:
                logger.error("❌ No brands found")
                return

            if self.sample_only:
                brands = brands[:1]  # Only first brand for sample
                logger.info(f"📋 Sample mode: Processing only {brands[0]['name']}")

            total_vehicles = 0

            for brand in brands:
                try:
                    logger.info(f"🔄 Processing brand: {brand['name']}")

                    # Get models for this brand
                    models = self.get_brand_models(brand['url'], brand['name'])

                    for model in models:
                        try:
                            # Get variants for this model
                            variants = self.get_model_variants(model['url'], model['name'], brand['name'])

                            for variant in variants:
                                try:
                                    # Extract detailed vehicle data
                                    vehicle_data = self.extract_vehicle_details(variant)
                                    if vehicle_data:
                                        self.vehicle_data.append(vehicle_data)
                                        total_vehicles += 1
                                        logger.info(f"✅ Extracted: {vehicle_data['Car Name']}")

                                    # Delay between requests
                                    time.sleep(2)

                                except Exception as e:
                                    logger.error(f"❌ Error processing variant {variant['name']}: {e}")
                                    continue

                        except Exception as e:
                            logger.error(f"❌ Error processing model {model['name']}: {e}")
                            continue

                except Exception as e:
                    logger.error(f"❌ Error processing brand {brand['name']}: {e}")
                    continue

            logger.info(f"🎉 Scraping completed! Total vehicles: {total_vehicles}")

        except Exception as e:
            logger.error(f"❌ Critical error in scraping: {e}")
            import traceback
            traceback.print_exc()

    def save_to_csv(self, filename='ssg_vehicles_data.csv'):
        """Save extracted data to CSV with exact 19 fields"""
        if not self.vehicle_data:
            logger.warning("⚠️ No data to save")
            return None

        try:
            # Ensure all 19 required fields are present
            required_fields = [
                'Car Name', 'Year', 'Run', 'Steering', 'Body Type', 'Transmission Type',
                'Body Class', 'Engine', 'Engine Code', 'Production Period', 'Car URL',
                'Make URL', 'Catalog Title', 'Accessories', 'Folder Name', 'Large Images Only',
                'Category/Subfolder info', 'More Info extracted details', 'All extra metadata'
            ]

            # Fill missing fields with empty strings
            for vehicle in self.vehicle_data:
                for field in required_fields:
                    if field not in vehicle:
                        vehicle[field] = ""

            # Create DataFrame with exact field order
            df = pd.DataFrame(self.vehicle_data)[required_fields]

            # Save to CSV
            df.to_csv(filename, index=False, encoding='utf-8-sig')
            logger.info(f"✅ Data saved to {filename} ({len(df)} records)")

            # Print summary
            logger.info("📊 Data Summary:")
            for col in df.columns:
                non_empty = df[col].astype(str).str.strip().ne('').sum()
                logger.info(f"  {col}: {non_empty}/{len(df)} records have data")

            return df

        except Exception as e:
            logger.error(f"❌ Error saving CSV: {e}")
            return None

    def close(self):
        """Close browser and cleanup"""
        try:
            if self.driver:
                self.driver.quit()
                logger.info("✅ Browser closed successfully")
        except Exception as e:
            logger.error(f"Error closing browser: {e}")


def main():
    """Main execution function"""
    print("🚗 SSG Asia Vehicle Data Scraper")
    print("📋 This script extracts vehicle data with exact 19 fields")
    print("📁 Images are organized into folders by vehicle name")
    print("-" * 60)

    # Ask user for scraping mode
    mode = input("Enter 'sample' for sample data or 'full' for complete scraping: ").strip().lower()
    sample_only = (mode == 'sample')

    if sample_only:
        print("📋 Sample mode: Will extract 1-2 vehicles for client approval")
    else:
        print("🔄 Full mode: Will extract all available vehicles")

    scraper = None
    try:
        # Initialize scraper
        print("🔄 Initializing scraper...")
        scraper = SSGVehicleScraper(headless=False, sample_only=sample_only)

        # Start scraping
        print("🔄 Starting data extraction...")
        scraper.scrape_all_vehicles()

        # Save results
        filename = 'ssg_sample_data.csv' if sample_only else 'ssg_complete_data.csv'
        print(f"🔄 Saving results to {filename}...")
        df = scraper.save_to_csv(filename)

        if df is not None and not df.empty:
            print(f"\n🎉 Success! Extracted {len(df)} vehicles")
            print(f"📄 CSV File: {filename}")
            print(f"📁 Images Directory: vehicle_images/")

            print("\n📋 Extracted Vehicles:")
            for idx, row in df.iterrows():
                print(f"  {idx + 1}. {row['Car Name']} ({row.get('Year', 'N/A')})")

            if sample_only:
                print("\n✅ Sample extraction complete!")
                print("📋 Please review the data and get client approval")
                print("🔄 Run with 'full' mode after approval for complete data")
        else:
            print("❌ No data extracted - please check the logs")

    except KeyboardInterrupt:
        print("\n⏹️ Interrupted by user")
    except Exception as e:
        logger.error(f"❌ Critical error: {e}")
        print(f"❌ Critical error: {e}")
    finally:
        if scraper:
            scraper.close()
            print("✅ Cleanup completed")


if __name__ == "__main__":
    main()