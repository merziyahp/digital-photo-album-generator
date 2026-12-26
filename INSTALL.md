# Install Photo Story

You download one file, unzip it, and open the app. You do not need to install anything else.

Open the [Releases page](../../releases/latest) and pick your file:

| Your computer | File |
| --- | --- |
| Mac with Apple Silicon (M1 or newer) | `Photo-Story-Mac-AppleSilicon.zip` |
| Windows PC (x64) | `Photo-Story-Windows.zip` |

On a Mac, click the Apple menu, then **About This Mac**, to see which chip you have. The Mac app needs an Apple M-series chip and macOS 15 or newer. Exported albums also open in a browser on Intel Macs.

## Mac

1. Double-click the downloaded zip. A folder appears, or **Photo Story** appears by itself.
2. Drag **Photo Story** into your **Applications** folder.
3. Double-click **Photo Story**.
4. If your Mac says it can’t verify the developer, and you downloaded this ZIP from the Photo Story release page, open **System Settings → Privacy & Security → Open Anyway**. Confirm when asked. This records an exception for that copy of the app. [Apple’s first-launch instructions](https://support.apple.com/en-us/102445)

## Windows

1. Right-click the downloaded zip and choose **Extract All**. Do not run the app from inside the zip.
2. Open the extracted folder, then the **Photo Story** folder, and double-click **Photo Story**.
3. If you see **Windows protected your PC**, and you downloaded this ZIP from the Photo Story release page, you can select **More info → Run anyway** if Windows offers it. Some security policies block downloads without offering that choice. [Microsoft’s explanation of SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)

## Why does my computer warn me?

These ZIPs have no verified publisher signature. macOS may require confirmation in Privacy & Security. Windows can show a SmartScreen warning when the download is unfamiliar. Use the official release page and proceed only if you trust the download. If the OS reports malware, says the app is damaged, or blocks it entirely, stop there and keep your security settings in place.

Each GitHub release lists the checksums of its ZIP files. The **Actions** tab shows how GitHub built and tested them.

## What the app does with your photos

- It reads your photo folder. It does not change or delete your originals.
- It does not upload your photos. Albums are made and saved on your computer.
- While you edit, the draft page may download two fonts from Google. No photos are sent. The finished album you export does not do this.

## Make your first album

1. Put the photos and videos you want in one folder on your computer.
2. Open Photo Story and click **Choose photo folder**. Large folders can take several minutes. The window may look stuck while it works.
3. Your album opens in your web browser.

## Optional AI help

You can create, edit, and share an album without an AI account. To get help after your draft opens, choose **Start with my story** or **Change design**, then copy the prompt into Codex or Claude Code on your computer. Use your own account in that tool. The prompt works with or without the plugin. For the optional plugin, choose **Set up AI help** and select your AI tool. Follow its one-time setup steps, then go back to the prompt.

If you share a story or the assistant reads file names and dates, that information goes to the AI provider you choose. The prompt asks the assistant to get permission before looking at photos. Start with your story before editing if you want it to replace the draft’s chapters and picks.
