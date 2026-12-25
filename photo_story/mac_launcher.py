"""Native folder chooser for bundled macOS builds."""

from AppKit import (NSAlert, NSApplication, NSApplicationActivationPolicyRegular, NSBackingStoreBuffered,
                    NSMakeRect, NSMenu, NSMenuItem, NSModalResponseOK, NSOpenPanel, NSTextField, NSWindow, NSWindowStyleMaskTitled)
from Foundation import NSDate, NSRunLoop

from . import common, serve


def open_dialog(album_from_folder):
    application = NSApplication.sharedApplication()
    application.setActivationPolicy_(NSApplicationActivationPolicyRegular)
    menu = NSMenu.alloc().init()
    top = NSMenuItem.alloc().init()
    menu.addItem_(top)
    app_menu = NSMenu.alloc().init()
    app_menu.addItem_(NSMenuItem.alloc().initWithTitle_action_keyEquivalent_('Quit Photo Story', 'terminate:', 'q'))
    top.setSubmenu_(app_menu)
    application.setMainMenu_(menu)
    application.activateIgnoringOtherApps_(True)
    choose = NSAlert.alloc().init()
    choose.setMessageText_('Photo Story')
    choose.setInformativeText_('Choose a photo folder to make an album, or open a project you already started.')
    for label in ('Choose photo folder', 'Open existing album', 'Cancel'):
        choose.addButtonWithTitle_(label)
    response = choose.runModal()
    if response not in (1000, 1001):
        return
    picker = NSOpenPanel.openPanel()
    picker.setCanChooseFiles_(False)
    picker.setCanChooseDirectories_(True)
    picker.setAllowsMultipleSelection_(False)
    picker.setPrompt_('Choose folder')
    if picker.runModal() != NSModalResponseOK:
        return
    source = str(picker.URL().path())
    window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        NSMakeRect(0, 0, 470, 120), NSWindowStyleMaskTitled, NSBackingStoreBuffered, False)
    window.setTitle_('Photo Story')
    status = NSTextField.labelWithString_('Opening your album…')
    status.setFrame_(NSMakeRect(24, 43, 422, 30))
    window.contentView().addSubview_(status)
    window.center()
    window.makeKeyAndOrderFront_(None)

    def progress(message):
        status.setStringValue_(message)
        window.display()
        NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.025))

    try:
        folder = album_from_folder(source, progress) if response == 1000 else common.load(source).dir
    except (OSError, RuntimeError, ValueError, SystemExit) as error:
        window.orderOut_(None)
        alert = NSAlert.alloc().init()
        alert.setMessageText_('Could not open the album')
        alert.setInformativeText_(str(error))
        alert.runModal()
        return
    window.orderOut_(None)
    # Keep the native event loop responsive so Quit stops the local server.
    from threading import Thread

    Thread(target=serve.main, args=(folder, 0), kwargs={'open_browser': True}, daemon=True).start()
    application.run()
