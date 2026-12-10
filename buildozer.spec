[app]
title = Saper
package.name = saper
package.domain = org.upox
source.dir = .
source.include_exts = py,jpg,wav,png
version = 7.3
icon.filename = %(source.dir)s/icon.png
requirements = python3,kivy==2.3.0
orientation = portrait
fullscreen = 0
android.api = 34
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a

[buildozer]
log_level = 2
