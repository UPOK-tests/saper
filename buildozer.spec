[app]
title = DonDon
package.name = don_don
package.domain = org.upox
source.dir = .
source.include_exts = py,jpg,wav,png,mp3,ttf
source.exclude_dirs = .github,.git,bin,.buildozer
version = 10.4
icon.filename = %(source.dir)s/icon.png
requirements = python3,kivy==2.3.0
orientation = portrait
fullscreen = 0
android.api = 34
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 0
