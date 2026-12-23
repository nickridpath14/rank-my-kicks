import os
import re
import html
import shutil
from pathlib import Path
from datetime import datetime
import yaml
import markdown

# ==============================================================================
# SITE CONFIGURATION
# ==============================================================================
POSTS_DIR = Path("posts")
IMAGES_DIR = Path("images")
OUTPUT_DIR = Path("dist")

SITE_NAME = "Rank My Kicks"
SITE_TAGLINE = "Honest running shoe reviews, performance breakdowns, and S-to-F tier rankings."
CONTACT_EMAIL = "nick@ridpath.com"
PROFILE_IMAGE = "images/profile.webp"
DEFAULT_SHOE_IMAGE = "images/placeholder-shoe.svg"
CUSTOM_DOMAIN = "rankmykicks.com"
SITE_URL = f"https://{CUSTOM_DOMAIN}"

SUPPORTED_IMAGE_EXTS = (".avif", ".webp", ".jpg", ".jpeg", ".png", ".svg")

POST_TYPES = {
    "review": {
        "label": "Shoe Review",
        "badge_class": "bg-emerald-950/90 text-emerald-300 border border-emerald-700/60",
    },
    "blog": {
        "label": "Blog Post",
        "badge_class": "bg-sky-950/90 text-sky-300 border border-sky-700/60",
    },
}

# Classic S-F Tier color definitions
TIERS = {
    "S": {"label": "S Tier", "desc": "God Tier", "badge_class": "bg-[#ff7f7f] text-[#4a0000]"},
    "A": {"label": "A Tier", "desc": "Excellent", "badge_class": "bg-[#ffbf7f] text-[#5c2b00]"},
    "B": {"label": "B Tier", "desc": "Great", "badge_class": "bg-[#ffdf7f] text-[#5c4d00]"},
    "C": {"label": "C Tier", "desc": "Good", "badge_class": "bg-[#ffff7f] text-[#4d4d00]"},
    "D": {"label": "D Tier", "desc": "Mediocre", "badge_class": "bg-[#bfff7f] text-[#1a4d00]"},
    "F": {"label": "F Tier", "desc": "Avoid", "badge_class": "bg-[#ff7fff] text-[#4d004d]"},
}

DEFAULT_TIER = {
    "label": "Unranked",
    "desc": "Unranked",
    "badge_class": "bg-slate-700 text-slate-300",
}


# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================
def slugify(text: str) -> str:
    """Convert any post title or filename into a clean URL-safe slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def find_local_image_path(image_path: str) -> str:
    """Locate a local image in images/, checking .avif/.webp/etc. fallbacks if needed."""
    clean_path = image_path.lstrip("./")
    candidate = Path(clean_path)

    if candidate.exists():
        return candidate.as_posix()

    # Check alternative extensions (prioritizing AVIF and WebP)
    for ext in SUPPORTED_IMAGE_EXTS:
        alt = candidate.with_suffix(ext)
        if alt.exists():
            return alt.as_posix()

    # Case-insensitive filename match inside images/
    if IMAGES_DIR.exists():
        target_stem = candidate.stem.lower()
        for file_path in IMAGES_DIR.iterdir():
            if file_path.is_file() and file_path.stem.lower() == target_stem:
                return file_path.as_posix()

    return DEFAULT_SHOE_IMAGE


def resolve_image_src(image_path: str, prefix: str = "") -> str:
    """Resolve an image path for HTML <img> tags."""
    if not image_path:
        image_path = DEFAULT_SHOE_IMAGE
    if image_path.startswith(("http://", "https://", "/")):
        return image_path

    resolved = find_local_image_path(image_path)
    if CUSTOM_DOMAIN:
        return f"/{resolved}"
    return f"{prefix}{resolved}"


def resolve_og_image(image_path: str) -> str:
    """Resolve an image path into a full https://rankmykicks.com/... URL for previews."""
    target = image_path if image_path else DEFAULT_SHOE_IMAGE
    if target.startswith(("http://", "https://")):
        return target

    resolved = find_local_image_path(target.lstrip("/"))
    return f"{SITE_URL.rstrip('/')}/{resolved}"


def parse_markdown_file(filepath: Path) -> dict:
    """Read a Markdown post file, parse YAML frontmatter, and render HTML content."""
    raw_content = filepath.read_text(encoding="utf-8")
    frontmatter = {}
    markdown_body = raw_content

    if raw_content.startswith("---"):
        parts = raw_content.split("---", 2)
        if len(parts) >= 3:
            try:
                frontmatter = yaml.safe_load(parts[1]) or {}
            except yaml.YAMLError as exc:
                print(f"Warning: Invalid YAML frontmatter in {filepath}: {exc}")
                frontmatter = {}
            markdown_body = parts[2].strip()

    md_converter = markdown.Markdown(
        extensions=["extra", "fenced_code", "tables", "nl2br"]
    )
    body_html = md_converter.convert(markdown_body)

    post_title = str(
        frontmatter.get("post_title")
        or frontmatter.get("shoe_name")
        or filepath.stem.replace("-", " ").title()
    ).strip()

    post_subtitle = str(
        frontmatter.get("post_subtitle")
        or frontmatter.get("review_title")
        or ""
    ).strip()

    tier_raw = str(frontmatter.get("tier") or "C").upper().strip()
    tier = tier_raw[0] if tier_raw and tier_raw[0] in TIERS else "C"

    raw_date = frontmatter.get("date") or datetime.now().strftime("%Y-%m-%d")
    if hasattr(raw_date, "strftime"):
        date_str = raw_date.strftime("%Y-%m-%d")
        display_date = raw_date.strftime("%b %d, %Y")
    else:
        date_str = str(raw_date).strip()
        try:
            display_date = datetime.strptime(date_str, "%Y-%m-%d").strftime("%b %d, %Y")
        except ValueError:
            display_date = date_str

    excerpt = str(frontmatter.get("excerpt") or "").strip()
    if not excerpt:
        plain_text = re.sub(r"<[^>]+>", "", body_html)
        plain_text = re.sub(r"\s+", " ", plain_text).strip()
        excerpt = (plain_text[:155] + "...") if len(plain_text) > 155 else plain_text

    post_type_raw = str(
        frontmatter.get("post_type") or frontmatter.get("category_tag") or ""
    ).lower().strip()

    if post_type_raw in ("blog", "blog post", "post", "article", "general"):
        post_type = "blog"
    elif post_type_raw in ("review", "shoe review", "running shoe review", "shoe"):
        post_type = "review"
    else:
        has_review_meta = bool(frontmatter.get("tier"))
        post_type = "review" if has_review_meta else "blog"

    image_val = str(frontmatter.get("image") or "").strip() or DEFAULT_SHOE_IMAGE
    buy_link = str(frontmatter.get("buy_link") or "").strip()

    return {
        "slug": slugify(str(frontmatter.get("slug") or filepath.stem)),
        "post_type": post_type,
        "post_title": post_title,
        "post_subtitle": post_subtitle,
        "tier": tier,
        "date": date_str,
        "display_date": display_date,
        "image": image_val,
        "buy_link": buy_link,
        "excerpt": excerpt,
        "body_html": body_html,
    }


# ==============================================================================
# HTML TEMPLATE COMPONENTS
# ==============================================================================
def render_shared_head(title: str, description: str, og_image: str, og_url: str) -> str:
    """Return the HTML <head> section including SEO and OpenGraph social meta tags."""
    safe_title = html.escape(title)
    safe_desc = html.escape(description)
    safe_img = html.escape(resolve_og_image(og_image))
    safe_url = html.escape(og_url)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_title}</title>
    <meta name="description" content="{safe_desc}">

    <!-- OpenGraph / Discord / iMessage / Social Preview Tags -->
    <meta property="og:type" content="article">
    <meta property="og:site_name" content="{html.escape(SITE_NAME)}">
    <meta property="og:title" content="{safe_title}">
    <meta property="og:description" content="{safe_desc}">
    <meta property="og:image" content="{safe_img}">
    <meta property="og:url" content="{safe_url}">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{safe_title}">
    <meta name="twitter:description" content="{safe_desc}">
    <meta name="twitter:image" content="{safe_img}">

    <!-- Tailwind CSS + Typography Plugin & Lucide Icons -->
    <script src="https://cdn.tailwindcss.com?plugins=typography"></script>
    <script src="https://unpkg.com/lucide@latest"></script>
    <style>
        .card-hover {{
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
        }}
        .card-hover:hover {{
            transform: translateY(-3px);
            box-shadow: 0 12px 24px -6px rgba(0, 0, 0, 0.45);
        }}
    </style>
</head>"""


def render_navbar(home_href: str) -> str:
    """Return the sticky top navigation bar and copy-link toast notification."""
    return f"""
    <!-- Toast Notification -->
    <div id="toast" class="fixed bottom-4 right-4 bg-emerald-600 text-white px-4 py-2 rounded-lg shadow-lg transform transition-all duration-300 translate-y-20 opacity-0 z-[100] flex items-center gap-2">
        <i data-lucide="check-circle" class="w-4 h-4"></i>
        <span>Link copied to clipboard!</span>
    </div>

    <!-- Navbar -->
    <nav class="bg-slate-900/95 backdrop-blur border-b border-slate-800 text-white shadow-lg sticky top-0 z-40">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div class="flex items-center justify-between h-16">
                <a href="{home_href}" class="flex items-center gap-2 hover:opacity-85 transition">
                    <i data-lucide="footprints" class="text-emerald-400 h-7 w-7"></i>
                    <span class="font-bold text-xl tracking-tight">{html.escape(SITE_NAME)}</span>
                </a>

                <!-- Desktop Navigation -->
                <div class="hidden md:flex items-center gap-2">
                    <button type="button" onclick="openAboutModal()" class="px-3 py-2 rounded-md text-sm font-medium hover:bg-slate-800 transition">About</button>
                    <a href="mailto:{CONTACT_EMAIL}" class="px-3 py-2 rounded-md text-sm font-medium bg-emerald-600 hover:bg-emerald-700 transition">Contact</a>
                </div>

                <!-- Mobile Hamburger Button -->
                <div class="md:hidden flex items-center">
                    <button id="mobileMenuBtn" type="button" aria-label="Toggle Menu" class="p-2 rounded-md text-slate-400 hover:text-white hover:bg-slate-800 focus:outline-none">
                        <i data-lucide="menu" class="h-6 w-6"></i>
                    </button>
                </div>
            </div>
        </div>

        <!-- Mobile Dropdown Menu -->
        <div id="mobileMenu" class="hidden md:hidden bg-slate-900 border-t border-slate-800">
            <div class="px-3 pt-2 pb-3 space-y-1">
                <button type="button" onclick="openAboutModal(); toggleMobileMenu();" class="w-full text-left block px-3 py-2 rounded-md text-base font-medium hover:bg-slate-800">About</button>
                <a href="mailto:{CONTACT_EMAIL}" class="block px-3 py-2 rounded-md text-base font-medium text-emerald-400 hover:bg-slate-800">Contact</a>
            </div>
        </div>
    </nav>"""


def render_footer_and_modals(asset_prefix: str = "") -> str:
    """Return the site footer, About modal, and shared JavaScript helpers."""
    profile_src = html.escape(resolve_image_src(PROFILE_IMAGE, asset_prefix))
    fallback_src = html.escape(resolve_image_src(DEFAULT_SHOE_IMAGE, asset_prefix))

    return f"""
    <!-- Footer -->
    <footer class="bg-slate-900 border-t border-slate-800 text-slate-500 py-8 text-center text-sm mt-12">
        <p class="font-medium">Powered by Github and Caffeine.</p>
    </footer>

    <!-- About Modal -->
    <div id="aboutModal" class="fixed inset-0 z-50 hidden overflow-y-auto" role="dialog" aria-modal="true">
        <div class="flex items-center justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
            <div class="fixed inset-0 bg-black bg-opacity-80 transition-opacity" onclick="closeAboutModal()"></div>
            <span class="hidden sm:inline-block sm:align-middle sm:h-screen">&#8203;</span>
            <div class="inline-block align-bottom bg-slate-900 rounded-xl text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg w-full border border-slate-700">
                <div class="bg-slate-900 px-6 pt-6 pb-5">
                    <div class="text-center">
                        <div class="mx-auto h-32 w-32 rounded-full overflow-hidden mb-4 border-4 border-emerald-900 shadow-md bg-slate-800 flex items-center justify-center">
                            <img src="{profile_src}" alt="Profile" onerror="this.src='{fallback_src}'" class="h-full w-full object-cover">
                        </div>
                        <h3 class="text-2xl font-bold text-white">About {html.escape(SITE_NAME)}</h3>
                        <p class="text-sm text-slate-300 leading-relaxed mt-3">
                            Welcome to {html.escape(SITE_NAME)}! This is where I document my personal experiences with various running shoes.
                            I review and rank them based on performance, comfort, and value to help you find your next pair—whether
                            you're hunting for a daily trainer or a race-day super shoe.
                        </p>
                    </div>
                </div>
                <div class="bg-slate-800 px-6 py-3 flex justify-end border-t border-slate-700">
                    <button type="button" onclick="closeAboutModal()" class="px-4 py-2 rounded-md border border-slate-600 bg-slate-700 text-sm font-medium text-slate-200 hover:bg-slate-600 transition">
                        Close
                    </button>
                </div>
            </div>
        </div>
    </div>

    <script>
        const mobileMenuBtn = document.getElementById('mobileMenuBtn');
        const mobileMenu = document.getElementById('mobileMenu');
        const toast = document.getElementById('toast');

        function toggleMobileMenu() {{
            if (mobileMenu) {{
                mobileMenu.classList.toggle('hidden');
            }}
        }}

        if (mobileMenuBtn) {{
            mobileMenuBtn.addEventListener('click', toggleMobileMenu);
        }}

        function openAboutModal() {{
            document.getElementById('aboutModal').classList.remove('hidden');
        }}

        function closeAboutModal() {{
            document.getElementById('aboutModal').classList.add('hidden');
        }}

        function showToast() {{
            toast.classList.remove('translate-y-20', 'opacity-0');
            setTimeout(() => {{
                toast.classList.add('translate-y-20', 'opacity-0');
            }}, 3000);
        }}

        function copyCurrentUrl() {{
            const url = window.location.href;
            if (navigator.clipboard && window.isSecureContext) {{
                navigator.clipboard.writeText(url).then(showToast).catch(() => fallbackCopy(url));
            }} else {{
                fallbackCopy(url);
            }}
        }}

        function fallbackCopy(text) {{
            const ta = document.createElement('textarea');
            ta.value = text;
            ta.style.position = 'fixed';
            ta.style.opacity = '0';
            document.body.appendChild(ta);
            ta.select();
            try {{
                document.execCommand('copy');
                showToast();
            }} catch (err) {{
                console.error('Copy failed', err);
            }}
            document.body.removeChild(ta);
        }}

        document.addEventListener('keydown', (event) => {{
            if (event.key === 'Escape') {{
                closeAboutModal();
                if (mobileMenu) {{
                    mobileMenu.classList.add('hidden');
                }}
            }}
        }});

        lucide.createIcons();
    </script>"""


# ==============================================================================
# PAGE BUILDERS
# ==============================================================================
def build_index_page(posts: list) -> str:
    """Generate the main blog index page with search, post-type tags, and S-F tier filters."""
    fallback_img = html.escape(resolve_image_src(DEFAULT_SHOE_IMAGE, ""))
    cards_html = []

    for post in posts:
        tier_info = TIERS.get(post["tier"], DEFAULT_TIER)
        type_info = POST_TYPES.get(post["post_type"], POST_TYPES["review"])
        img_src = html.escape(resolve_image_src(post["image"], ""))

        search_blob = html.escape(
            f"{post['post_title']} {post['post_subtitle']} {type_info['label']} tier {post['tier']}".lower()
        )

        tier_badge_html = (
            f'<span class="px-2.5 py-1 rounded-md text-xs font-extrabold tracking-wide shadow {tier_info["badge_class"]}">{tier_info["label"]}</span>'
            if post["post_type"] == "review"
            else ""
        )

        subtitle_html = (
            f'<p class="text-sm font-medium text-slate-300 mt-0.5">{html.escape(post["post_subtitle"])}</p>'
            if post["post_subtitle"]
            else ""
        )

        cards_html.append(f"""
        <article class="post-card card-hover group bg-slate-900 border border-slate-800 hover:border-emerald-500/60 rounded-xl overflow-hidden flex flex-col"
                 data-search="{search_blob}" data-tier="{post['tier']}" data-post-type="{post['post_type']}">
            <a href="posts/{post['slug']}.html" class="block relative overflow-hidden bg-slate-800">
                <img src="{img_src}" alt="{html.escape(post['post_title'])}" onerror="this.src='{fallback_img}'"
                     class="w-full h-48 object-fill group-hover:scale-105 transition duration-300">
                <div class="absolute top-3 left-3 flex items-center gap-2">
                    {tier_badge_html}
                    <span class="px-2.5 py-1 rounded-md text-xs font-semibold shadow backdrop-blur {type_info['badge_class']}">
                        {type_info['label']}
                    </span>
                </div>
            </a>
            <div class="p-5 flex flex-col flex-grow">
                <div class="flex items-center justify-between text-xs text-slate-400 mb-2">
                    <span class="text-emerald-400 font-semibold">{html.escape(type_info['label'])}</span>
                    <span>{html.escape(post['display_date'])}</span>
                </div>
                <a href="posts/{post['slug']}.html" class="block">
                    <h2 class="text-xl font-bold text-white group-hover:text-emerald-400 transition leading-snug">
                        {html.escape(post['post_title'])}
                    </h2>
                    {subtitle_html}
                </a>
                <p class="text-sm text-slate-400 mt-3 line-clamp-3 flex-grow">
                    {html.escape(post['excerpt'])}
                </p>
                <div class="mt-4 pt-4 border-t border-slate-800 flex items-center justify-end text-xs text-slate-400">
                    <a href="posts/{post['slug']}.html" class="text-emerald-400 font-semibold hover:text-emerald-300 inline-flex items-center gap-1">
                        Read More <i data-lucide="arrow-right" class="w-3.5 h-3.5"></i>
                    </a>
                </div>
            </div>
        </article>""")

    type_buttons = [
        '<button type="button" data-type-filter="ALL" class="type-filter-btn px-3.5 py-1.5 rounded-full text-xs font-bold bg-emerald-600 text-white transition">All Posts</button>',
        '<button type="button" data-type-filter="review" class="type-filter-btn px-3.5 py-1.5 rounded-full text-xs font-bold bg-slate-800 text-slate-300 hover:bg-slate-700 border border-slate-700 transition">Shoe Review</button>',
        '<button type="button" data-type-filter="blog" class="type-filter-btn px-3.5 py-1.5 rounded-full text-xs font-bold bg-slate-800 text-slate-300 hover:bg-slate-700 border border-slate-700 transition">Blog Post</button>',
    ]

    tier_buttons = [
        '<button type="button" data-filter="ALL" class="tier-filter-btn px-3 py-1 rounded-full text-xs font-bold bg-slate-700 text-white border border-slate-600 transition">All Tiers</button>'
    ]
    for tier_key in TIERS:
        tier_buttons.append(
            f'<button type="button" data-filter="{tier_key}" class="tier-filter-btn px-3 py-1 rounded-full text-xs font-bold bg-slate-800 text-slate-300 hover:bg-slate-700 border border-slate-700 transition">{tier_key} Tier</button>'
        )

    head_html = render_shared_head(
        title=f"{SITE_NAME} - Running Shoe Reviews & Rankings",
        description=SITE_TAGLINE,
        og_image=PROFILE_IMAGE,
        og_url=SITE_URL,
    )

    return f"""{head_html}
<body class="bg-slate-950 text-slate-200 font-sans min-h-screen flex flex-col">
    {render_navbar("index.html")}

    <!-- Hero & Search -->
    <header class="bg-slate-900 border-b border-slate-800 py-10 px-4">
        <div class="max-w-4xl mx-auto text-center space-y-4">
            <h1 class="text-3xl md:text-5xl font-extrabold text-white tracking-tight">Running Shoe Reviews & Rankings</h1>
            <p class="text-base md:text-lg text-slate-400 max-w-2xl mx-auto">{html.escape(SITE_TAGLINE)}</p>

            <!-- Search Bar -->
            <div class="relative max-w-lg mx-auto pt-2">
                <div class="absolute inset-y-0 left-0 pl-3.5 pt-2 flex items-center pointer-events-none">
                    <i data-lucide="search" class="h-5 w-5 text-slate-500"></i>
                </div>
                <input
                    type="text"
                    id="searchInput"
                    class="block w-full pl-11 pr-4 py-3 border border-slate-700 rounded-full bg-slate-800 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 transition text-sm"
                    placeholder="Search by shoe, title, or topic..."
                >
            </div>

            <!-- Post Type Filter Pills -->
            <div class="flex flex-wrap justify-center gap-2 pt-2" id="typeFilters">
                {"".join(type_buttons)}
            </div>

            <!-- Tier Filter Pills -->
            <div class="flex flex-wrap justify-center gap-2" id="tierFilters">
                {"".join(tier_buttons)}
            </div>
            <p id="resultCount" class="text-xs text-slate-500 h-4"></p>
        </div>
    </header>

    <!-- Blog Post Feed -->
    <main class="flex-grow max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-10">
        <div id="postsGrid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {"".join(cards_html)}
        </div>

        <div id="noResults" class="hidden flex-col items-center justify-center py-20 text-center">
            <i data-lucide="ghost" class="h-14 w-14 text-slate-600 mb-3"></i>
            <h3 class="text-lg font-semibold text-white">No matching posts found</h3>
            <p class="text-sm text-slate-500 mt-1">Try adjusting your search or filter selections.</p>
        </div>
    </main>

    {render_footer_and_modals("")}

    <script>
        const searchInput = document.getElementById('searchInput');
        const cards = Array.from(document.querySelectorAll('.post-card'));
        const typeFilterBtns = Array.from(document.querySelectorAll('.type-filter-btn'));
        const tierFilterBtns = Array.from(document.querySelectorAll('.tier-filter-btn'));
        const noResults = document.getElementById('noResults');
        const resultCount = document.getElementById('resultCount');
        let activeType = 'ALL';
        let activeTier = 'ALL';

        function applyFilters() {{
            const query = searchInput.value.toLowerCase().trim();
            let visibleCount = 0;

            cards.forEach(card => {{
                const matchesSearch = !query || card.dataset.search.includes(query);
                const matchesType = activeType === 'ALL' || card.dataset.postType === activeType;
                const matchesTier = activeTier === 'ALL' || (card.dataset.postType === 'review' && card.dataset.tier === activeTier);

                if (matchesSearch && matchesType && matchesTier) {{
                    card.classList.remove('hidden');
                    visibleCount++;
                }} else {{
                    card.classList.add('hidden');
                }}
            }});

            noResults.classList.toggle('hidden', visibleCount > 0);
            noResults.classList.toggle('flex', visibleCount === 0);

            if (query || activeType !== 'ALL' || activeTier !== 'ALL') {{
                resultCount.textContent = `Showing ${{visibleCount}} of ${{cards.length}} posts`;
            }} else {{
                resultCount.textContent = '';
            }}
        }}

        searchInput.addEventListener('input', applyFilters);

        typeFilterBtns.forEach(btn => {{
            btn.addEventListener('click', () => {{
                activeType = btn.dataset.typeFilter;
                typeFilterBtns.forEach(b => {{
                    b.classList.remove('bg-emerald-600', 'text-white');
                    b.classList.add('bg-slate-800', 'text-slate-300', 'border', 'border-slate-700');
                }});
                btn.classList.remove('bg-slate-800', 'text-slate-300', 'border', 'border-slate-700');
                btn.classList.add('bg-emerald-600', 'text-white');
                applyFilters();
            }});
        }});

        tierFilterBtns.forEach(btn => {{
            btn.addEventListener('click', () => {{
                activeTier = btn.dataset.filter;
                tierFilterBtns.forEach(b => {{
                    b.classList.remove('bg-slate-700', 'text-white', 'border-slate-600');
                    b.classList.add('bg-slate-800', 'text-slate-300', 'border', 'border-slate-700');
                }});
                btn.classList.remove('bg-slate-800', 'text-slate-300', 'border', 'border-slate-700');
                btn.classList.add('bg-slate-700', 'text-white', 'border-slate-600');
                applyFilters();
            }});
        }});
    </script>
</body>
</html>"""


def build_post_page(post: dict) -> str:
    """Generate a dedicated static HTML page for an individual review or blog post."""
    tier_info = TIERS.get(post["tier"], DEFAULT_TIER)
    type_info = POST_TYPES.get(post["post_type"], POST_TYPES["review"])
    post_url = f"{SITE_URL.rstrip('/')}/posts/{post['slug']}.html"
    fallback_img = html.escape(resolve_image_src(DEFAULT_SHOE_IMAGE, "../"))

    page_title = (
        f"{post['post_title']}: {post['post_subtitle']} | {SITE_NAME}"
        if post["post_subtitle"]
        else f"{post['post_title']} | {SITE_NAME}"
    )

    head_html = render_shared_head(
        title=page_title,
        description=post["excerpt"],
        og_image=post["image"],
        og_url=post_url,
    )

    hero_src = html.escape(resolve_image_src(post["image"], "../"))
    hero_img_html = f"""
        <div class="mb-8 rounded-xl overflow-hidden border border-slate-800 bg-slate-900">
            <img src="{hero_src}" alt="{html.escape(post['post_title'])}" onerror="this.src='{fallback_img}'" class="w-full h-[420px] object-fill">
        </div>"""

    tier_badge_html = (
        f'<span class="px-2.5 py-1 rounded-md text-xs font-extrabold tracking-wide {tier_info["badge_class"]}">{tier_info["label"]} — {tier_info["desc"]}</span>'
        if post["post_type"] == "review"
        else ""
    )

    subtitle_html = (
        f'<p class="text-xl text-slate-400 mt-2 font-medium">{html.escape(post["post_subtitle"])}</p>'
        if post["post_subtitle"]
        else ""
    )

    buy_section_html = ""
    if post["buy_link"]:
        buy_section_html = f"""
        <div class="mt-10 p-6 bg-slate-900 border border-slate-800 rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
                <h3 class="text-lg font-bold text-white">Check out the {html.escape(post['post_title'])}</h3>
            </div>
            <a href="{html.escape(post['buy_link'])}" target="_blank" rel="noopener noreferrer"
               class="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm transition flex-shrink-0">
                Buy Now <i data-lucide="external-link" class="w-4 h-4"></i>
            </a>
        </div>"""

    return f"""{head_html}
<body class="bg-slate-950 text-slate-200 font-sans min-h-screen flex flex-col">
    {render_navbar("../index.html")}

    <main class="flex-grow max-w-3xl w-full mx-auto px-4 sm:px-6 py-8 md:py-12">
        <!-- Back Button & Copy Share Link -->
        <div class="flex items-center justify-between mb-6">
            <a href="../index.html" class="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-emerald-400 transition">
                <i data-lucide="arrow-left" class="w-4 h-4"></i> Back to All Posts
            </a>
            <button type="button" onclick="copyCurrentUrl()" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs font-medium text-slate-300 hover:text-white hover:border-slate-700 transition">
                <i data-lucide="share-2" class="w-3.5 h-3.5"></i> Share Post
            </button>
        </div>

        <!-- Review / Post Header -->
        <header class="mb-8">
            <div class="flex flex-wrap items-center gap-3 mb-3">
                <span class="px-2.5 py-1 rounded-md text-xs font-semibold {type_info['badge_class']}">
                    {type_info['label']}
                </span>
                {tier_badge_html}
                <span class="text-sm text-slate-500">• {html.escape(post['display_date'])}</span>
            </div>
            <h1 class="text-3xl md:text-5xl font-extrabold text-white tracking-tight leading-tight">
                {html.escape(post['post_title'])}
            </h1>
            {subtitle_html}
        </header>

        {hero_img_html}

        <!-- Markdown Review Content -->
        <article class="prose prose-invert prose-emerald prose-lg max-w-none leading-relaxed">
            {post['body_html']}
        </article>

        {buy_section_html}
    </main>

    {render_footer_and_modals("../")}
</body>
</html>"""


# ==============================================================================
# MAIN BUILD EXECUTION
# ==============================================================================
def build():
    """Clean dist/, copy local images, compile Markdown posts, and write static site files."""
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    (OUTPUT_DIR / "posts").mkdir(parents=True, exist_ok=True)

    # Copy everything in images/ to dist/images/
    if IMAGES_DIR.exists():
        shutil.copytree(IMAGES_DIR, OUTPUT_DIR / "images")
    else:
        (OUTPUT_DIR / "images").mkdir(parents=True, exist_ok=True)

    # Parse all Markdown posts in posts/
    posts = []
    if POSTS_DIR.exists():
        for md_path in sorted(POSTS_DIR.glob("*.md")):
            posts.append(parse_markdown_file(md_path))

    # Sort newest posts first
    posts.sort(key=lambda item: item["date"], reverse=True)

    # Render each post page
    for post in posts:
        post_html = build_post_page(post)
        output_file = OUTPUT_DIR / "posts" / f"{post['slug']}.html"
        output_file.write_text(post_html, encoding="utf-8")

    # Render homepage
    index_html = build_index_page(posts)
    (OUTPUT_DIR / "index.html").write_text(index_html, encoding="utf-8")

    # Prevent GitHub Pages from running Jekyll processing
    (OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # Write custom domain CNAME file for GitHub Pages
    if CUSTOM_DOMAIN:
        (OUTPUT_DIR / "CNAME").write_text(f"{CUSTOM_DOMAIN}\n", encoding="utf-8")

    print(f"Successfully built {len(posts)} post(s) into '{OUTPUT_DIR}/'.")


if __name__ == "__main__":
    build()