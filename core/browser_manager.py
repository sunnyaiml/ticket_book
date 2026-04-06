"""
Browser lifecycle management using Playwright persistent context.

Key optimization: Uses Chrome profile DIRECTLY (no copy) to save 15-30 seconds.
Requires Chrome to be closed before launch.
"""
import os
import platform
import shutil
import subprocess

from playwright.async_api import async_playwright

from config.constants import DESKTOP_USER_AGENT, DEFAULT_VIEWPORT, IRCTC_TRAIN_SEARCH_URL


class BrowserManager:
    def __init__(self, config, event_bus):
        self.config = config
        self.event_bus = event_bus
        self.playwright = None
        self.context = None
        self.page = None
        self._temp_profile = None

    def _find_chrome_path(self):
        """Auto-detect Chrome executable path."""
        custom = self.config["BROWSER"].get("chrome_executable", "")
        if custom and os.path.exists(custom):
            return custom

        if platform.system() == "Windows":
            candidates = [
                os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
                os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
            ]
        elif platform.system() == "Darwin":
            candidates = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
        else:
            candidates = ["/usr/bin/google-chrome", "/usr/bin/chromium-browser", "/usr/bin/chromium"]

        for path in candidates:
            if os.path.exists(path):
                return path
        return None

    def _get_profile_path(self):
        """Get Chrome user data directory."""
        custom = self.config["BROWSER"].get("profile_path", "")
        if custom and os.path.isdir(custom):
            return custom

        if platform.system() == "Windows":
            return os.path.expandvars(r"%LocalAppData%\Google\Chrome\User Data")
        elif platform.system() == "Darwin":
            return os.path.expanduser("~/Library/Application Support/Google/Chrome")
        else:
            return os.path.expanduser("~/.config/google-chrome")

    def _get_profile_dir(self):
        """Get Chrome profile directory name (e.g., 'Default', 'Profile 1')."""
        return self.config["BROWSER"].get("profile_dir", "") or "Default"

    def is_chrome_running(self):
        """Check if Chrome is currently running."""
        try:
            if platform.system() == "Windows":
                result = subprocess.run(
                    ["tasklist", "/FI", "IMAGENAME eq chrome.exe"],
                    capture_output=True, text=True, timeout=5
                )
                return "chrome.exe" in result.stdout.lower()
            else:
                result = subprocess.run(
                    ["pgrep", "-x", "chrome"],
                    capture_output=True, timeout=5
                )
                return result.returncode == 0
        except Exception:
            return False

    def kill_chrome(self):
        """Force-kill Chrome process."""
        try:
            if platform.system() == "Windows":
                subprocess.run(["taskkill", "/f", "/im", "chrome.exe"],
                               capture_output=True, timeout=10)
            else:
                subprocess.run(["pkill", "-9", "chrome"], capture_output=True, timeout=10)
        except Exception:
            pass

    def _create_lightweight_profile(self, source_path, profile_dir):
        """Create a lightweight session profile copying only essential files."""
        import tempfile
        temp_base = os.path.join(tempfile.gettempdir(), "irctc-fast-profiles")
        os.makedirs(temp_base, exist_ok=True)
        session_dir = os.path.join(temp_base, f"session-{os.getpid()}")

        if os.path.exists(session_dir):
            shutil.rmtree(session_dir, ignore_errors=True)
        os.makedirs(session_dir, exist_ok=True)

        # Copy only essential files from profile
        essential_files = ["Cookies", "Cookies-journal", "Local State", "Login Data", "Login Data-journal"]
        profile_src = os.path.join(source_path, profile_dir)
        profile_dst = os.path.join(session_dir, profile_dir)
        os.makedirs(profile_dst, exist_ok=True)

        for fname in essential_files:
            src = os.path.join(profile_src, fname)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(profile_dst, fname))

        # Copy Local State from root
        local_state = os.path.join(source_path, "Local State")
        if os.path.exists(local_state):
            shutil.copy2(local_state, os.path.join(session_dir, "Local State"))

        self._temp_profile = session_dir
        return session_dir

    async def launch(self):
        """Launch browser with persistent context."""
        self.event_bus.emit("log", message="Launching browser...", level="info")

        chrome_path = self._find_chrome_path()
        profile_path = self._get_profile_path()
        profile_dir = self._get_profile_dir()
        use_direct = self.config["BROWSER"].get("use_direct_profile", True)

        # Determine user data directory
        if use_direct:
            if self.is_chrome_running():
                if self.config["BROWSER"].get("close_chrome_before_launch", True):
                    self.event_bus.emit("log", message="Chrome is running. Closing it...", level="info")
                    self.kill_chrome()
                    import asyncio
                    # Verify Chrome is truly dead (up to 10 seconds)
                    chrome_killed = False
                    for attempt in range(20):
                        await asyncio.sleep(0.5)
                        if not self.is_chrome_running():
                            self.event_bus.emit("log",
                                message=f"Chrome stopped after {(attempt + 1) * 0.5:.1f}s",
                                level="info")
                            chrome_killed = True
                            break
                    if not chrome_killed:
                        self.event_bus.emit("log",
                            message="Chrome still running after 10s, using lightweight profile",
                            level="info")
                        use_direct = False
                else:
                    self.event_bus.emit("log",
                                        message="Chrome running, falling back to lightweight profile copy",
                                        level="info")
                    use_direct = False

        if use_direct:
            user_data_dir = profile_path
        else:
            user_data_dir = self._create_lightweight_profile(profile_path, profile_dir)

        self.playwright = await async_playwright().start()

        launch_args = [
            f"--profile-directory={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--start-maximized",
            "--disable-notifications",
            "--disable-background-networking",
            "--disable-sync",
            "--disable-translate",
            "--metrics-recording-only",
            "--no-service-autorun",
        ]

        try:
            self.context = await self.playwright.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                executable_path=chrome_path,
                headless=self.config["BOT_CONFIG"].get("headless_mode", False),
                args=launch_args,
                viewport=DEFAULT_VIEWPORT,
                user_agent=DESKTOP_USER_AGENT,
                ignore_default_args=["--enable-automation"],
            )
        except Exception as e:
            if use_direct and ("DevTools" in str(e) or "lock" in str(e).lower()
                              or "Timeout" in str(e)):
                self.event_bus.emit("log",
                    message="Direct profile failed, falling back to lightweight copy",
                    level="info")
                user_data_dir = self._create_lightweight_profile(profile_path, profile_dir)
                self.context = await self.playwright.chromium.launch_persistent_context(
                    user_data_dir=user_data_dir,
                    executable_path=chrome_path,
                    headless=self.config["BOT_CONFIG"].get("headless_mode", False),
                    args=launch_args,
                    viewport=DEFAULT_VIEWPORT,
                    user_agent=DESKTOP_USER_AGENT,
                    ignore_default_args=["--enable-automation"],
                )
            else:
                raise

        # Anti-detection JS
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => false });
        """)

        # Use existing page or create new one
        if self.context.pages:
            self.page = self.context.pages[0]
        else:
            self.page = await self.context.new_page()

        self.event_bus.emit("log", message="Browser launched successfully", level="info")
        return self.page

    async def navigate_to_irctc(self):
        """Navigate to IRCTC train search page."""
        self.event_bus.emit("log", message="Navigating to IRCTC...", level="info")
        await self.page.goto(IRCTC_TRAIN_SEARCH_URL, wait_until="domcontentloaded")
        self.event_bus.emit("log", message="IRCTC loaded", level="info")

    async def close(self):
        """Close browser and cleanup."""
        try:
            if self.context:
                await self.context.close()
        except Exception:
            pass
        try:
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass
        if self._temp_profile and os.path.exists(self._temp_profile):
            shutil.rmtree(self._temp_profile, ignore_errors=True)
        self.context = None
        self.page = None
        self.playwright = None
