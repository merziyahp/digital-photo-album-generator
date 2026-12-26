# Install Photo Story

You download one file, unzip it, and open the app. You do not need to install anything else.

Open the [Releases page](../../releases/latest) and pick your file:

| Your computer | File |
| --- | --- |
| Mac with Apple Silicon (M1 or newer) | `Photo-Story-Mac-AppleSilicon.zip` |
| Windows PC (x64) | `Photo-Story-Windows.zip` |

On a Mac, click the Apple menu, then **About This Mac**, to see which chip you have. The Mac app needs an Apple M-series chip and macOS 15 or newer. Exported albums also open in a browser on Intel Macs.

If your computer shows a warning when you open the app, see [first-launch instructions](#first-time-opening-photo-story).

## Mac

1. Double-click the downloaded zip. A folder appears, or **Photo Story** appears by itself.
2. Drag **Photo Story** into your **Applications** folder.
3. Double-click **Photo Story**.

## Windows

1. Right-click the downloaded zip and choose **Extract All**.
2. Open the extracted folder, then the **Photo Story** folder, and double-click **Photo Story**.

<a name="first-time-opening-photo-story"></a>

## First time opening Photo Story? Read this!

Follow these steps only if you downloaded the ZIP from the [official Photo Story release](../../releases/latest) and trust it.

### Mac shows “Photo Story” Not Opened

1. Click **Done** on the warning.
2. Open **System Settings → Privacy & Security** and scroll down to **Security**.
3. Click **Open Anyway** next to Photo Story, then confirm. macOS saves the approval for this copy. [Apple’s first-launch instructions](https://support.apple.com/en-us/102445#if-you-want-to-open-an-app-that-hasnt-been-notarized-or-is-from-an-unidentified-developer)

### Windows shows “Windows protected your PC”

1. Click **More info**.
2. If Windows offers **Run anyway**, click it to open Photo Story. Some PCs with stricter security settings may block the app entirely. [Microsoft’s SmartScreen guide](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)

## Why does my computer warn me?

These ZIPs have no verified publisher signature. macOS may require confirmation in Privacy & Security. Windows can show a SmartScreen warning when the download is unfamiliar.

If your computer reports malware, says the app is damaged, or blocks it entirely, stop and keep your security settings in place.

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
