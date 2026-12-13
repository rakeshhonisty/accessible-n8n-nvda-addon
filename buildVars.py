# -*- coding: UTF-8 -*-
# Build variables for Accessible n8n NVDA add-on.
# Consumed by build.py (and compatible with community add-on store template).

addon_info = {
    # Add-on internal module name (must match the globalPlugins package folder).
    "addon_name": "accessible_n8n",
    # Human readable summary shown in NVDA's Add-on Store / manager.
    "addon_summary": "Accessible n8n Workflow Manager",
    # Longer description.
    "addon_description": (
        "Enables visually impaired and blind screen reader users to manage, "
        "build, wire, run, test, and monitor n8n automation workflows, manage API "
        "credentials, and utilize workflow templates through an accessible "
        "keyboard-driven interface without requiring the graphical web canvas."
    ),
    "addon_version": "1.1.3",
    "addon_author": "Dr. Rakesh <rakesh.honistyboy@gmail.com>",
    "addon_url": "https://github.com/rakeshhonisty/accessible-n8n-nvda-addon",
    "addon_sourceURL": "https://github.com/rakeshhonisty/accessible-n8n-nvda-addon",
    "addon_docFileName": "readme.html",
    "addon_minimumNVDAVersion": "2021.1",
    "addon_lastTestedNVDAVersion": "2026.2.0",
    "addon_updateChannel": None,
    "addon_license": "GPL v2",
    "addon_licenseURL": "https://www.gnu.org/licenses/old-licenses/gpl-2.0.html",
}

# Files/directories, relative to the addon/ folder, that make up the package.
addon_package_dirs = ["globalPlugins", "doc"]
