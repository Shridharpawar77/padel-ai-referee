"""The pages' footer (session P): every page a visitor sees names the models, says it is a free, non-commercial demo
and links to the README's credits; the demo page and the app's home link to the same method write-up and deck."""

import re

import pytest

from padel import paths

REPO = paths.ROOT
CREDIT = "Models: RF-DETR (Roboflow), RTMPose (OpenMMLab), WASB, TransNetV2, OpenCLIP. A free,\n        non-commercial demo."
CREDITS_LINK = 'href="https://github.com/Shridharpawar77/padel-ai-referee#credits"'


@pytest.mark.parametrize("page", ["src/demo/index.html", "src/upload/index.html", "src/upload/run.html"])
def test_every_page_credits_the_models_and_links_to_the_credits(page):
    footer = (REPO / page).read_text().split('<footer class="site-footer">', 1)[1].split("</footer>", 1)[0]
    assert CREDIT in footer and CREDITS_LINK in footer


def test_the_demo_page_and_the_apps_home_link_to_the_same_method_and_deck():
    def links(path: str) -> dict:
        text = (REPO / path).read_text()
        return {name: re.search(rf'^const {name} = "(.*)";', text, re.M).group(1) for name in ("METHOD_URL", "DECK_URL")}

    assert links("src/demo/app.js") == links("src/upload/home.js")
    assert links("src/demo/app.js")["DECK_URL"].endswith("/blob/main/docs/deck.pdf")
