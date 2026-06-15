from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time

USERNAME = "alirazaabbasi785@gmail.com"
PASSWORD = "123abcDEF"


def main():
    # Setup Chrome options for stability
    chrome_options = Options()
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-logging"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    # Use WebDriver Manager to automatically handle ChromeDriver
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    try:
        print("🌐 Opening website...")
        driver.get("https://www.ssg.asia/")
        driver.maximize_window()

        wait = WebDriverWait(driver, 20)

        print("🔍 Looking for Enter button...")
        enter_button = wait.until(EC.element_to_be_clickable((By.LINK_TEXT, "Enter")))
        driver.execute_script("arguments[0].click();", enter_button)
        print("✅ Clicked Enter button")

        # Wait a moment for the login form to appear
        time.sleep(2)

        print("🔍 Looking for login form...")

        # Wait for the username field to be present and visible
        username_field = wait.until(EC.visibility_of_element_located((By.NAME, "userlogin")))
        password_field = wait.until(EC.visibility_of_element_located((By.NAME, "userpassword")))

        print("✅ Found login form fields")

        print("📝 Filling login credentials...")

        # Clear and fill username field
        username_field.clear()
        username_field.send_keys(USERNAME)
        print(f"✅ Entered username: {USERNAME}")

        # Clear and fill password field  
        password_field.clear()
        password_field.send_keys(PASSWORD)
        print("✅ Entered password")

        # Small delay to ensure fields are filled
        time.sleep(1)

        print("🔐 Submitting login...")

        # Find and click the login button
        login_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//input[@name='login' and @value='Enter']")))
        driver.execute_script("arguments[0].click();", login_button)

        print("✅ Login submitted successfully!")

        # Wait to see the result
        time.sleep(5)

        # Check if login was successful
        current_url = driver.current_url
        print(f"📍 Current URL: {current_url}")

        # Look for signs of successful login
        page_source = driver.page_source.lower()

        if "welcome" in page_source or "dashboard" in page_source or "logout" in page_source:
            print("🎉 Login appears successful!")
        elif "login" in page_source and "password" in page_source:
            print("⚠️ Still on login page - check credentials")

            # Check for error messages
            try:
                error_elements = driver.find_elements(By.XPATH,
                                                      "//*[contains(text(), 'error') or contains(text(), 'invalid') or contains(text(), 'incorrect')]")
                if error_elements:
                    print("❌ Error messages found:")
                    for elem in error_elements:
                        if elem.is_displayed():
                            print(f"   - {elem.text}")
            except:
                pass
        else:
            print("✅ Redirected from login page - likely successful")

        print("\n🔍 Final page info:")
        print(f"Title: {driver.title}")
        print(f"URL: {driver.current_url}")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        print("📋 Full traceback:")
        traceback.print_exc()

    finally:
        print("\n⏳ Keeping browser open for inspection...")
        input("Press Enter to close the browser...")
        try:
            driver.quit()
        except:
            pass


if __name__ == "__main__":
    main()