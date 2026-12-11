"""More Playwright examples: form filling, search boxes, and video recording."""

from pathlib import Path
from playwright.sync_api import sync_playwright

from humanpace import Human


def run_examples(video_dir: str | Path = "videos") -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(record_video_dir=str(video_dir))
        page = context.new_page()
        page.set_content(
            """
            <form>
              <input id="search" placeholder="Search..." />
              <input id="name" placeholder="Name" />
              <input id="email" placeholder="Email" />
              <button id="submit" type="button">Submit</button>
            </form>
            """
        )
        human = Human(page, seed=42, wpm=65, typo_rate=0.02)

        # 1. Search box
        human.type("#search", "playwright human typing\n")

        # 2. Form filling
        human.type("#name", "Suman Luitel")
        human.type("#email", "me@umakanta.com.np")
        human.click("#submit")

        context.close()
        browser.close()


if __name__ == "__main__":
    run_examples()
