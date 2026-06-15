from time import sleep
from datetime import datetime
from os import system, name as os_name
from base64 import b64encode
from io import BytesIO
from requests import Session, post
from re import findall
from selenium import webdriver
from colorama import Fore, init
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By

init(autoreset=True)

text = """
██████╗  █████╗ ███████╗    ██╗  ██╗ █████╗ ██████╗ ███████╗
██╔══██╗██╔══██╗██╔════╝    ██║  ██║██╔══██╗██╔══██╗██╔════╝
██████╔╝███████║█████╗      ███████║███████║██████╔╝█████╗  
██╔══██╗██╔══██║██╔══╝      ██╔══██║██╔══██║██╔══██╗██╔══╝  
██║  ██║██║  ██║██║         ██║  ██║██║  ██║██║  ██║███████╗
╚═╝  ╚═╝╚═╝  ╚═╝╚═╝         ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝
       R A F - H A R E   P A T T E R N """


class Zefoy:
    def __init__(self):
        self.driver = self.setup_browser()
        self.sent = 0
        self.option = None
        self.clear_command = 'cls' if os_name == 'nt' else 'clear'

        self.paths = {
            "followers": "/html/body/div[6]/div/div[2]/div/div/div[2]/div/button",
            "hearts": "/html/body/div[6]/div/div[2]/div/div/div[3]/div/button",
            "comment_hearts": "/html/body/div[6]/div/div[2]/div/div/div[4]/div/button",
            "views": "/html/body/div[6]/div/div[2]/div/div/div[5]/div/button",
            "shares": "/html/body/div[6]/div/div[2]/div/div/div[6]/div/button",
            "favorites": "/html/body/div[6]/div/div[2]/div/div/div[7]/div/button",
        }

        self.tasks = {
            1: (lambda: self.driver.find_element(By.XPATH, self.paths["followers"]).click(), "7"),
            2: (lambda: self.driver.find_element(By.XPATH, self.paths["hearts"]).click(), "8"),
            3: (lambda: self.driver.find_element(By.XPATH, self.paths["comment_hearts"]).click(), "9"),
            4: (lambda: self.driver.find_element(By.XPATH, self.paths["views"]).click(), "10"),
            5: (lambda: self.driver.find_element(By.XPATH, self.paths["shares"]).click(), "11"),
            6: (lambda: self.driver.find_element(By.XPATH, self.paths["favorites"]).click(), "12")
        }

    @staticmethod
    def setup_browser():
        options = Options()
        options.add_experimental_option("detach", True)
        options.add_experimental_option("excludeSwitches", ["enable-logging"])
        return webdriver.Chrome(options=options, service=Service(ChromeDriverManager().install()))

    @staticmethod
    def solve():
        session = Session()
        session.headers = {
            'authority': 'zefoy.com',
            'origin': 'https://zefoy.com',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36',
        }

        while True:
            source_code = session.get('https://zefoy.com').text.replace('&amp;', '&')

            matches = findall(r'type="text" name="(.*?)" oninput="this.value', source_code)
            if not matches:
                print("❌ Captcha field not found. Zefoy may be blocking this request.")
                return None

            token_answer = matches[0]
            captcha_urls = findall(r'img src="([^"]*)"', source_code)
            if not captcha_urls:
                print("❌ Captcha image not found.")
                return None

            captcha_url = captcha_urls[0]
            image_response = session.get("https://zefoy.com" + captcha_url)
            encoded_image = b64encode(BytesIO(image_response.content).read()).decode('utf-8')

            captcha_answer = post("https://platipus9999.pythonanywhere.com/", json={
                'captcha': encoded_image,
                'current_time': datetime.now().strftime("%H:%M:%S")
            }).json().get("result", "")

            data = {token_answer: captcha_answer, 'token': ''}
            session.post('https://zefoy.com', data=data)
            if 'PHPSESSID' in session.cookies:
                return {'name': 'PHPSESSID', 'value': session.cookies.get('PHPSESSID')}

    def send_bot(self, search_button, url_box, vid_info, div):
        element = self.driver.find_element(By.XPATH, url_box)
        element.clear()
        element.send_keys(vid_info)
        self.driver.find_element(By.XPATH, search_button).click()
        sleep(3)

        ratelimit_seconds, full = self.check_submit()
        if "(s)" in str(full):
            self.main_sleep(ratelimit_seconds)
            self.driver.find_element(By.XPATH, search_button).click()
            sleep(2)

        sleep(3)
        send_button = f'/html/body/div[{div}]/div/div/div[1]/div/form/button'
        self.driver.find_element(By.XPATH, send_button).click()
        self.sent += 1
        print(self._print(f"Sent {self.sent} times."))
        sleep(4)
        self.send_bot(search_button, url_box, vid_info, div)

    def main_sleep(self, delay):
        while delay > 0:
            sleep(1)
            delay -= 1
            self.change_title(f"Cooldown: {delay}s")

    @staticmethod
    def convert(mins: int, secs: int) -> int:
        return mins * 60 + secs + 4 if mins != 0 else secs + 4

    def check_submit(self):
        remaining = f'//*[@id="{self.tasks[self.option][1]}"]/span'
        try:
            element = self.driver.find_element(By.XPATH, remaining)
        except Exception:
            return None, None

        if "READY" in element.text:
            return True, True

        if "seconds for your next submit" in element.text:
            try:
                minutes = int(element.text.split("Please wait ")[1].split(" ")[0])
                seconds = int(element.text.split("(s) ")[1].split(" ")[0])
                return self.convert(minutes, seconds), element.text
            except Exception:
                return 60, element.text

        return 30, None

    def check_status(self):
        statuses = {}
        for key, path in self.paths.items():
            try:
                element = self.driver.find_element(By.XPATH, path)
                statuses[key] = f"{Fore.GREEN}[WORKS]" if element.is_enabled() else f"{Fore.RED}[OFFLINE]"
            except Exception:
                statuses[key] = f"{Fore.RED}[ERROR]"
        return statuses

    @staticmethod
    def _print(msg, status="-"):
        return f" {Fore.WHITE}[{Fore.CYAN}{status}{Fore.WHITE}] {msg}"

    @staticmethod
    def change_title(title):
        system(f'title {title}' if os_name == 'nt' else '')

    def wait_for_xpath(self, xpath):
        while True:
            try:
                self.driver.find_element(By.XPATH, xpath)
                break
            except Exception:
                sleep(1)

    def main(self):
        system(self.clear_command)
        print(Fore.CYAN + text + "\n")
        self.driver.get("https://zefoy.com")

        print(self._print("Solving The Captcha"))
        cookie = self.solve()
        if not cookie:
            print("❌ Could not solve captcha. Exiting.")
            return

        self.driver.add_cookie(cookie)
        self.driver.refresh()

        self.wait_for_xpath(self.paths["views"])
        system(self.clear_command)

        status = self.check_status()
        for i, key in enumerate(status, 1):
            print(self._print(f"{key}: {status[key]}", str(i)))

        try:
            self.option = int(input(self._print("Choose Option (Number): ")))
            video_url = input(self._print("Enter Video URL: "))
            task_func, div = self.tasks[self.option]
            task_func()
        except Exception:
            print("❌ Invalid option or error during selection.")
            return

        video_url_box = f'/html/body/div[{div}]/div/form/div/input'
        search_box = f'/html/body/div[{div}]/div/form/div/div/button'
        self.send_bot(search_box, video_url_box, video_url, div)


if __name__ == "__main__":
    Zefoy().main()
