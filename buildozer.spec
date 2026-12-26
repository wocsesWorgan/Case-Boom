[app]
title = Case Boom
package.name = caseboom
package.domain = org.wocses
source.dir = .
source.include_exts = py,png,ttf
version = 1.1
requirements = python3,kivy
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #14082E
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
