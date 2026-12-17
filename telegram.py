"""Reads the school's public Telegram channel, so the bot knows what the school posts there.

It uses the page t.me/s/<channel>, which Telegram shows to everyone without signing in.
Only the text of a post can be read, not words inside a photo or a PDF.
"""
import time
from datetime import datetime
from html.parser import HTMLParser

import httpx

KEEP_DAYS = 90
MAX_PAGES = 12  # Telegram shows about 20 posts on a page


class CannotRead(Exception):
    """The message is shown on the admin website."""


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.posts = []
        self.depth = 0        # how many <div> we are inside
        self.text_depth = 0   # the depth of the post's text, or 0 outside of it
        self.link = None

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        names = (attributes.get("class") or "").split()
        if tag == "div":
            self.depth += 1
            number = (attributes.get("data-post") or "").rpartition("/")[2]
            if "tgme_widget_message" in names and number.isdigit():
                self.posts.append({"number": int(number), "text": "", "added": None})
            elif "js-message_text" in names and not self.text_depth and self.posts:
                self.text_depth = self.depth
        elif tag == "time" and self.posts and attributes.get("datetime"):
            self.posts[-1]["added"] = datetime.fromisoformat(attributes["datetime"]).timestamp()
        elif self.text_depth and tag == "br":
            self.posts[-1]["text"] += "\n"
        elif self.text_depth and tag == "a":
            self.link = (attributes.get("href") or "", len(self.posts[-1]["text"]))

    def handle_endtag(self, tag):
        if tag == "div":
            if self.depth == self.text_depth:
                self.text_depth = 0
            self.depth -= 1
        elif tag == "a" and self.link and self.text_depth:
            address, start = self.link
            label = self.posts[-1]["text"][start:].strip()
            if address.startswith("http") and label[:1] not in "@#" and label.rstrip("/") not in address:
                self.posts[-1]["text"] += f" ({address})"  # "Register here" is useless without its address
            self.link = None

    def handle_data(self, data):
        if self.text_depth:
            self.posts[-1]["text"] += data


def read_page(html):
    page = _Page()
    page.feed(html)
    return [dict(post, text=post["text"].strip()) for post in page.posts if post["added"]]


def fetch(channel, before=None):
    try:
        response = httpx.get(f"https://t.me/s/{channel}", params={"before": before} if before else None, timeout=15,
                             headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"})
    except httpx.HTTPError as error:
        raise CannotRead("Telegram did not answer. It will be tried again later.") from error
    if response.is_redirect or response.status_code == 404:
        raise CannotRead(f"@{channel} has no public posts. It must be a public channel, not a group or a person.")
    if response.status_code != 200:
        raise CannotRead("Telegram did not answer. It will be tried again later.")
    return read_page(response.text)


def recent_posts(channel, fetch=fetch):
    """{number: post} for everything from the last three months. Raises CannotRead rather than return only a part."""
    oldest_wanted = time.time() - KEEP_DAYS * 24 * 60 * 60
    found, before = {}, None
    for _ in range(MAX_PAGES):
        page = fetch(channel, before)
        if not page:
            if before is None:
                raise CannotRead(f"@{channel} has no public posts. It must be a public channel, not a group or a person.")
            break
        found.update({post["number"]: post for post in page if post["added"] >= oldest_wanted})
        first = min(page, key=lambda post: post["number"])
        if first["added"] < oldest_wanted or first["number"] <= 1 or first["number"] == before:
            break
        before = first["number"]
    return found


def update(store, channel, fetch=fetch):
    """Make the saved posts the same as the channel: new, changed, deleted and too old ones."""
    posts = recent_posts(channel, fetch)
    saved = {name: item for name, item in store.information().items() if name.startswith("post:")}
    wanted = {f"post:{number}": post for number, post in posts.items() if post["text"]}

    for name, post in wanted.items():
        old = saved.get(name, {})
        if old.get("channel") != channel:
            old = {}
        if old.get("text") != post["text"]:
            store.save_information(name, {"text": post["text"], "added": post["added"], "channel": channel,
                                          "hidden": old.get("hidden", False)})
    for name in saved.keys() - wanted.keys():
        store.delete_information(name)


def disconnect(store):
    for name in store.information():
        if name.startswith("post:"):
            store.delete_information(name)
    store.delete_information("telegram")
