# 🤔 What is going on?

This is a full clanker built E-reader for the Gameboy. Ever since I saw the screen [Drew](https://drive.google.com/file/d/11IMe75MVlMv_imL12D-UjlCwxDRTgbdM/view) made for the DMG I just wanted to see text. The screen used 
was designed for crisp high resolution text, so there is no surprise to that.

## 👀 Overview

This tool will create a bootable ROM filled with the text of your choosing. It is designed to use ebooks as a source, but any text you want will work. Supported file types are, txt and epub.

It's designed to be fully grey scale to be compatible with the DMG and the screen setup Drew created. It will work on CGB also of course.

The Gameboy will boot up to a downsampled cover of the book, if it is available. Pressing A will take you to the menu. This will give you the option to resume reading from where you left off, to start from the beginning of the 
book, view the cover art again or toggle some settings.

The settings toggle some effects when changing pages. If these are distracting you can just turn them off. The page turn animation does cover up the brief blank screen when loading a new page.

It's compatible with the MBC5 mapper, allowing ROM sizes up to 8MB. They can be used with my other projects [8MB DUAL FLASH](https://github.com/sillyhatday/GAMEBOY-MBC5-DUAL-4_8MB) or
[8MB QUAD FLASH](https://github.com/sillyhatday/GAMEBOY-MBC5-QUAD-8MB) as well as any decent flashcart. Obviously, if your ROM is smaller than 8MB you can use a smaller cart. Most books I have tried come out under
2MB in size. The output files are padded to fill a flash chip. 1.2MB output will become 2MB, 700KB will become 1MB, etc.

I asked clanker-kun to add BPE encoding to the output ROM. This reduces the size of the ebook text by around 50%. 3000 pages at ~1.2MB -> 700KB when compressed. Wuthering Heights: 632KB text -> 351KB

## Usage

Creating a fresh new ROM is simple enough. There are two python scripts that do everything for you. One script takes the ebook epub content, cleans it up, extracts cover art and dumps text into a txt file. 
This txt file is used by the other python script to pack its content into a bootable ROM. You can pack the epub directly but results are mixed.

You can then copy it to your flashcart or a flashable cartridge with FlashGBX. Compatibility is with the MBC5 mapper.

### Dependencies (Optional)

pillow is used for packing cover art. Falls back to slow method if unavailable.

```
pip install pillow numpy
```

### epub2txt

Simplest use:
```
python3 epub2txt.py inputname.epub
```

If you wish to specify an output name:
```
python3 epub2txt.py inputname.epub -o outputname.txt
```

### pack

Building the ROM is as simple as:
```
python3 pack.py build inputname.txt
```

You can also specify and output name:
```
python3 pack.py build inputname.txt -o outputname.gb
```

<h2 align="center">Screenshots</h2>

<h3 align="center">Cover Art</h3>

<p align="center">
  <img src="Screenshots/01-cover.png" width="320" alt="Cover Art">
</p>

<h3 align="center">Menu - New & Resume</h3>

<p align="center">
  <img src="Screenshots/02-menu.png" width="320" alt="Starting a new book">
  <img src="Screenshots/06-menu-resume.png" width="320" alt="Resume reading">
</p>

<h3 align="center">Reading</h3>

<p align="center">
  <img src="Screenshots/03-chapter-1.png" width="320" alt="Reading">
</p>

<h3 align="center">Page Animation</h3>

<p align="center">
  <img src="Screenshots/page-turn.gif" width="320" alt="Page Animation">
</p>

<h2 align="center">Real Hardware</h2>

<p align="center">
  <tr>
    <td><img src="Screenshots/dracula-cover-art.jpg" width="320" alt="Cover art"></td>
    <td><img src="Screenshots/dracula-chapter-1.jpg" width="320" alt="Chapter 1"></td>
  </tr>
</p>

## 📝 Current Status

### 🟢 Done

- Create a basic ereader using clanker
- Add resume feature
- Reduce file output size

### 🔴 Todo

- Improve menu layout and graphics
- Add multi book support
- Quiet background chip tune low-fi (Not AI!)

## Version Log

| Version | Status | Notes |
| ------- | ------ | ----- |
| V0.1.0  | Initial | 3x8 font, 40 cols x 17 lines, page back/forward. |
| V0.2.0  | Old | Font size increase, line spacing fix, font table stored in bank 1 |
| V0.3.0  | Old | Fixed line endings showing as ?, invisible characters removed, list characters not mapped |
| V0.4.0  | Old | Created epub converter, long dashes mapped to hyphens |
| V0.5.0  | Old | Save feature added, title menu added, cover art option |
| V0.6.0  | Current | BPE compression added, animations & sound, numpy utilised with fallback |

## Links

🖇️ Bytendo Mods GitHub: https://github.com/bytendomods <br>
🐭 Bucket Mouse: https://github.com/Bucket-Mouse <br>
🛒 Natalie Shop: https://nataliethenerd.com/ <br>
🤓 Natalie GitHub: https://github.com/natalie-lang/natalie <br>
