import random, time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

MAIL = "https://mail.google.com/mail/u/0/#"
ACCOUNT = "https://myaccount.google.com/"
SEARCH = "https://www.google.com/search?q="


def pause(a=2.5, b=7.0):
    time.sleep(random.uniform(a, b))


def visible(driver, css):
    for el in driver.find_elements(By.CSS_SELECTOR, css):
        if el.is_displayed():
            return el
    return None


def click_label(driver, *labels):
    for lab in labels:
        el = visible(driver, '[aria-label="%s"]' % lab)
        if el:
            el.click()
            pause()
            return True
    return False


def select_all(driver):
    for css in ('div[role=checkbox][aria-label*="Select all"]', 'div[role=checkbox][aria-checked="false"]'):
        el = visible(driver, css)
        if el:
            el.click()
            pause(1.2, 2.5)
            return True
    return False


def goto(driver, frag, wait=(3.5, 7.0)):
    driver.get(MAIL + frag)
    pause(*wait)


def first_message(driver):
    for css in ('tr.zA', 'div[role=main] tr', 'div[role=main] [role=link]'):
        el = visible(driver, css)
        if el:
            el.click()
            pause(2.5, 5.5)
            return True
    return False


def back_to_list(driver):
    driver.get(MAIL + "inbox")
    pause()


def show_images(driver):
    if click_label(driver, "Show images", "Show trimmed content"):
        pause(2.0, 4.0)
        return True
    return False


def click_link(driver):
    el = visible(driver, "div.a3s a[href^='http']")
    if el:
        el.click()
        pause(4.0, 8.0)
        driver.switch_to.window(driver.window_handles[-1])
        pause(3.0, 6.0)
        if len(driver.window_handles) > 1:
            driver.close()
            driver.switch_to.window(driver.window_handles[0])
        return True
    return False


def reply(driver):
    if click_label(driver, "Reply"):
        pause(1.5, 3.0)
        body = visible(driver, "div[role=textbox][contenteditable=true], div[aria-label='Message Body']")
        if body:
            body.send_keys(random.choice([
                "Thanks, noted.", "Received, thank you.", "Got it, will check.",
                "Thanks for the update.", "Noted with thanks."]))
            pause(1.5, 3.5)
            body.send_keys(Keys.CONTROL, Keys.ENTER)
            pause(2.0, 4.0)
            return True
    return False


def not_spam(driver):
    return click_label(driver, "Not spam", "Not Spam")


def archive(driver):
    return click_label(driver, "Archive")


def delete(driver):
    return click_label(driver, "Delete")


def mark_read(driver):
    return click_label(driver, "Mark as read")


def star(driver):
    return click_label(driver, "Add star")


def important(driver):
    return click_label(driver, "Mark as important")


def report_spam(driver):
    return click_label(driver, "Report spam")


def login_wait(driver, ctx):
    pause(4, 8)


def open_account(driver, ctx):
    goto(driver, "inbox")


def account_wait(driver, ctx):
    pause(6, 12)


def check_activity(driver, ctx):
    driver.get(ACCOUNT + "security")
    pause(6, 11)


def check_accounts(driver, ctx):
    driver.get(ACCOUNT + "security")
    pause(5, 9)


def spam_all_notspam(driver, ctx):
    goto(driver, "spam")
    select_all(driver)
    not_spam(driver)


def spam_notspam_inbox_archive(driver, ctx):
    spam_all_notspam(driver, ctx)
    goto(driver, "inbox")
    first_message(driver)
    archive(driver)


def spam_notspam_inbox_delete(driver, ctx):
    spam_all_notspam(driver, ctx)
    goto(driver, "inbox")
    first_message(driver)
    delete(driver)


def spam_notspam_inbox_click_archive(driver, ctx):
    spam_all_notspam(driver, ctx)
    goto(driver, "inbox")
    first_message(driver)
    show_images(driver)
    click_link(driver)
    back_to_list(driver)
    archive(driver)


def spam_open_images_click_reply_notspam(driver, ctx):
    goto(driver, "spam")
    first_message(driver)
    show_images(driver)
    click_link(driver)
    reply(driver)
    not_spam(driver)


def spam_open_notspam(driver, ctx):
    goto(driver, "spam")
    first_message(driver)
    not_spam(driver)


def spam_notspam_inbox_full(driver, ctx):
    goto(driver, "spam")
    first_message(driver)
    not_spam(driver)
    goto(driver, "inbox")
    first_message(driver)
    show_images(driver)
    click_link(driver)
    back_to_list(driver)
    archive(driver)


def spam_notspam_inbox_images_archive(driver, ctx):
    goto(driver, "spam")
    first_message(driver)
    not_spam(driver)
    goto(driver, "inbox")
    first_message(driver)
    show_images(driver)
    archive(driver)


def spam_notspam_inbox_mark_all(driver, ctx):
    spam_all_notspam(driver, ctx)
    goto(driver, "inbox")
    select_all(driver)
    mark_read(driver)
    important(driver)
    star(driver)
    archive(driver)


def spam_star_notspam_inbox_full(driver, ctx):
    goto(driver, "spam")
    first_message(driver)
    star(driver)
    not_spam(driver)
    goto(driver, "inbox")
    first_message(driver)
    show_images(driver)
    click_link(driver)
    back_to_list(driver)
    archive(driver)


def spam_notspam_inbox_click_bysubject(driver, ctx):
    spam_all_notspam(driver, ctx)
    goto(driver, "inbox")
    first_message(driver)
    click_link(driver)
    back_to_list(driver)
    archive(driver)


def spam_notspam_inbox_mark_page(driver, ctx):
    spam_all_notspam(driver, ctx)
    goto(driver, "inbox")
    select_all(driver)
    important(driver)
    star(driver)
    mark_read(driver)
    archive(driver)


def spam_notspam_inbox_reply_archive(driver, ctx):
    spam_all_notspam(driver, ctx)
    goto(driver, "inbox")
    first_message(driver)
    reply(driver)
    back_to_list(driver)
    archive(driver)


def _line(name, fallback):
    try:
        from pathlib import Path
        base = Path(__file__).parent.parent / "instance" / "input"
        lines = [l.strip() for l in (base / name).read_text(encoding="utf-8").splitlines() if l.strip()]
        return random.choice(lines) if lines else fallback
    except Exception:
        return fallback


def spam_notspam_bysearch(driver, ctx):
    driver.get(SEARCH + _line("search.txt", "invoice").replace(" ", "+"))
    pause(3, 6)
    goto(driver, "spam")
    first_message(driver)
    not_spam(driver)


def spam_star_notspam_bysearch(driver, ctx):
    driver.get(SEARCH + _line("search.txt", "invoice").replace(" ", "+"))
    pause(3, 6)
    goto(driver, "spam")
    first_message(driver)
    star(driver)
    not_spam(driver)


def inbox_read_all_archive(driver, ctx):
    goto(driver, "inbox")
    select_all(driver)
    mark_read(driver)
    archive(driver)


def inbox_select_all_archive(driver, ctx):
    goto(driver, "inbox")
    select_all(driver)
    archive(driver)


def inbox_open_images_click_archive(driver, ctx):
    goto(driver, "inbox")
    first_message(driver)
    show_images(driver)
    click_link(driver)
    back_to_list(driver)
    archive(driver)


def inbox_archive_bypage(driver, ctx):
    goto(driver, "inbox")
    select_all(driver)
    archive(driver)
    pause(2, 4)
    select_all(driver)
    archive(driver)


def inbox_promotions_reportspam(driver, ctx):
    goto(driver, "category/promotions")
    first_message(driver)
    report_spam(driver)


def _compose(driver, text):
    el = visible(driver, 'div[role=button][gh="cm"], div[aria-label="Compose"]')
    if not el:
        return False
    el.click()
    pause(2.0, 4.0)
    to = visible(driver, "input[aria-label='To recipients'], input[peoplekit-id]")
    body = visible(driver, "div[role=textbox][contenteditable=true]")
    if not to or not body:
        return False
    to.send_keys("me")
    to.send_keys(Keys.ENTER)
    pause(1.0, 2.0)
    body.send_keys(text)
    pause(1.5, 3.0)
    body.send_keys(Keys.CONTROL, Keys.ENTER)
    pause(2.5, 5.0)
    return True


def inbox_send_random(driver, ctx):
    goto(driver, "inbox")
    _compose(driver, random.choice(["Checking in.", "Quick test.", "Hello, all good.", "Ping."]))


def inbox_send_oneline(driver, ctx):
    goto(driver, "inbox")
    _compose(driver, "Test message.")


def inbox_star_important_click_reply_return(driver, ctx):
    goto(driver, "inbox")
    first_message(driver)
    star(driver)
    important(driver)
    click_link(driver)
    reply(driver)
    back_to_list(driver)


def inbox_star_important_click_return(driver, ctx):
    goto(driver, "inbox")
    first_message(driver)
    star(driver)
    important(driver)
    click_link(driver)
    back_to_list(driver)


def spam_delete_all(driver, ctx):
    goto(driver, "spam")
    select_all(driver)
    delete(driver)


def inbox_delete_all(driver, ctx):
    goto(driver, "inbox")
    select_all(driver)
    delete(driver)


def clean_all_delete(driver, ctx):
    inbox_delete_all(driver, ctx)
    spam_delete_all(driver, ctx)


def spam_inbox_delete_bypage(driver, ctx):
    goto(driver, "spam")
    select_all(driver)
    delete(driver)
    goto(driver, "inbox")
    select_all(driver)
    delete(driver)


def add_contacts(driver, ctx):
    driver.get("https://contacts.google.com/")
    pause(5, 9)


def add_filters(driver, ctx):
    driver.get(MAIL + "settings/filters")
    pause(5, 9)


def storage_manager(driver, ctx):
    driver.get("https://drive.google.com/drive/quota")
    pause(5, 9)


def random_actions(driver, ctx):
    for term in random.sample(["weather today", "news", "python tutorial", "football results",
                               "cheap flights", "coffee shops"], 2):
        driver.get(SEARCH + term.replace(" ", "+"))
        pause(4, 8)


def youtube_watch(driver, ctx):
    driver.get("https://www.youtube.com/results?search_query=" + random.choice(
        ["music", "documentary", "how to cook", "technology review"]))
    pause(4, 8)
    el = visible(driver, "ytd-video-renderer a#video-title")
    if el:
        el.click()
        pause(20, 40)


def open_links(driver, ctx):
    try:
        from pathlib import Path
        base = Path(__file__).parent.parent / "instance" / "input" / "links.txt"
        links = [l.strip() for l in base.read_text(encoding="utf-8").splitlines() if l.strip()]
    except Exception:
        links = []
    for url in random.sample(links, min(2, len(links))):
        driver.get(url)
        pause(6, 12)


def _page(url):
    def run(driver, ctx):
        driver.get(url)
        pause(6, 10)
        print("     -> page opened, confirm manually")
    return run


ACTION = {
    "login_wait": login_wait,
    "open_account": open_account,
    "account_wait": account_wait,
    "check_activity": check_activity,
    "check_accounts": check_accounts,
    "spam_all_notspam": spam_all_notspam,
    "spam_notspam_inbox_archive": spam_notspam_inbox_archive,
    "spam_notspam_inbox_delete": spam_notspam_inbox_delete,
    "spam_notspam_inbox_click_archive": spam_notspam_inbox_click_archive,
    "spam_open_images_click_reply_notspam": spam_open_images_click_reply_notspam,
    "spam_open_notspam": spam_open_notspam,
    "spam_notspam_inbox_full": spam_notspam_inbox_full,
    "spam_notspam_inbox_images_archive": spam_notspam_inbox_images_archive,
    "spam_notspam_inbox_mark_all": spam_notspam_inbox_mark_all,
    "spam_star_notspam_inbox_full": spam_star_notspam_inbox_full,
    "spam_notspam_inbox_click_bysubject": spam_notspam_inbox_click_bysubject,
    "spam_notspam_inbox_mark_page": spam_notspam_inbox_mark_page,
    "spam_notspam_inbox_reply_archive": spam_notspam_inbox_reply_archive,
    "spam_notspam_bysearch": spam_notspam_bysearch,
    "spam_star_notspam_bysearch": spam_star_notspam_bysearch,
    "inbox_read_all_archive": inbox_read_all_archive,
    "inbox_select_all_archive": inbox_select_all_archive,
    "inbox_open_images_click_archive": inbox_open_images_click_archive,
    "inbox_archive_bypage": inbox_archive_bypage,
    "inbox_promotions_reportspam": inbox_promotions_reportspam,
    "inbox_send_random": inbox_send_random,
    "inbox_star_important_click_reply_return": inbox_star_important_click_reply_return,
    "inbox_star_important_click_return": inbox_star_important_click_return,
    "inbox_send_oneline": inbox_send_oneline,
    "spam_delete_all": spam_delete_all,
    "inbox_delete_all": inbox_delete_all,
    "clean_all_delete": clean_all_delete,
    "spam_inbox_delete_bypage": spam_inbox_delete_bypage,
    "add_contacts": add_contacts,
    "add_filters": add_filters,
    "storage_manager": storage_manager,
    "random_actions": random_actions,
    "youtube_watch": youtube_watch,
    "open_links": open_links,
    "change_language": _page(ACCOUNT + "personalinfo"),
    "change_password": _page(ACCOUNT + "security/password"),
    "notifications": _page(MAIL + "settings"),
    "change_recovery": _page(ACCOUNT + "security"),
    "signout_devices": _page(ACCOUNT + "security"),
    "disable_forwarding": _page(MAIL + "settings/fwd"),
    "remove_phone": _page(ACCOUNT + "security"),
    "auth_disable": _page(ACCOUNT + "security"),
    "auth_enable": _page(ACCOUNT + "security"),
    "disable_backup_code": _page(ACCOUNT + "security"),
    "auth_regenerate": _page(ACCOUNT + "security"),
}