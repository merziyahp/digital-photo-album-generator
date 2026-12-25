# Photo Story release checklist

## Build the three ZIPs from GitHub

1. If the project is still local, open this folder in GitHub Desktop and choose **Publish repository**. You can keep it private while testing the draft. Keep personal photos, album projects, and credentials out of the repository. [Publishing an existing repository](https://docs.github.com/en/desktop/adding-and-cloning-repositories/adding-an-existing-project-to-github-using-github-desktop)
2. In the repository, open **Actions → Build downloads → Run workflow**. Use the default branch. Select **Create a draft GitHub release using the version in pyproject.toml**, then click **Run workflow**. The first version is `v0.1.0`. Leave the option unchecked if you only want test ZIPs under the run’s **Artifacts**. [Running a workflow from GitHub](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
3. Wait for all three builds to pass. Open **Releases** in the repository and select the draft. It should include the files below and `SHA256SUMS.txt`. This workflow creates a draft for review. Publishing is a separate button.

| Computer | Download |
| --- | --- |
| Mac with an Apple chip | `Photo-Story-Mac-AppleSilicon.zip` |
| Intel Mac | `Photo-Story-Mac-Intel.zip` |
| Windows PC (x64) | `Photo-Story-Windows.zip` |

For a future version, change the version in [pyproject.toml](pyproject.toml) first. A pushed version tag such as `v0.1.0` also runs the workflow and creates a draft. Use one release method per version.

## Test with the computers you have

- [ ] Wait for **Verify Photo Story** and **Build downloads** to pass on GitHub. The build workflow extracts each actual ZIP on its target runner, checks the plugin catalogs, and imports JPEG, HEIC, and video before exporting an album. The import and export use the bundled media tools.
- [ ] On your Mac, download the draft ZIP through GitHub, unzip it into a new folder, and double-click the downloaded app. Use sample photos. Check **Choose photo folder → Edit album → Share album**. Unzip the export and open **Open album.html**.
- [ ] If you use the AI add-on, try **Set up AI help** in the tools available to you. Confirm a story proposal and a design preview work using a copy of a sample album. Note which host you tested.
- [ ] Record actual coverage in the draft release notes. A passing Windows or Intel Mac runner gives you automated ZIP coverage. If you lack that hardware, describe first-launch behavior on that platform as **not manually checked**. The CI checks run the bundled commands and the source browser suite. A double-click of a browser-downloaded app still needs a desktop check.

The extracted Apple Silicon test ZIP passed the import/export smoke test on the development Mac with a system-only PATH. The release run still needs to test the three ZIPs built by GitHub.

## Choose how to handle first launch

**Simplest for family and portfolio use:** keep the default unsigned ZIPs, label them clearly, and point people to [Install Photo Story](INSTALL.md). Some Windows setups will block an unsigned app entirely. Keep those downloads labeled with whatever testing you actually completed.

| Platform | Default ZIP | Signed release |
| --- | --- | --- |
| Mac | macOS may ask the user to approve this download in **Privacy & Security**. | Sign the app with a **Developer ID Application** certificate and submit it to Apple for **notarization**. The signature identifies the publisher and the notarization allows the standard first-open flow when Gatekeeper approves it. [Apple signing and notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) |
| Windows | SmartScreen may show an unknown publisher warning. Some devices offer **More info → Run anyway**. Managed policies can block it outright. | Sign the executable with a trusted Windows code-signing certificate or service. Windows can display the verified publisher. SmartScreen can still warn on a newly distributed download. [Microsoft SmartScreen guidance](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) |

Signing can be a separate release task if you already have the necessary credentials or decide the first-launch prompts are too much friction. For the first release, the workflow produces ZIPs without a verified publisher identity.

## Before pressing Publish

- [x] Add the [MIT License](LICENSE) for the Photo Story source.
- [ ] Confirm the redistribution terms for the exact bundled FFmpeg builds and dependencies. The ZIP records version, configuration, license text, and upstream references. Check that the required notices and corresponding source for the builds you actually ship are available. [FFmpeg licensing guidance](https://ffmpeg.org/legal.html)
- [ ] Review the three release assets, notes, and install instructions. Publish the draft when the checks above are done.
- [ ] Add the Mac and Windows download links to the README and your portfolio page. A screenshot from the synthetic demo is enough. Use one set of GitHub release files for both pages. [Linking directly to GitHub downloads](https://docs.github.com/en/repositories/releasing-projects-on-github/linking-to-releases)

## Earlier verification

- Source tests covered import, edit persistence, rollback, offline export, and design preview/apply/restore. The last source run passed 50 tests including the bundled AI setup commands.
- The draft and bulk move were spot-checked in the desktop browser using synthetic media. The later in-app AI setup was checked with a test harness. End-to-end plugin use in both signed-in AI tools remains a manual check.
- A synthetic 3,000-file project built in about 25 seconds and rescanned in about 0.6 seconds on the development Mac. Full-resolution albums and other computers can take longer.
