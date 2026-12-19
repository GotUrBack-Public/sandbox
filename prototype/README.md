# Data Management Library

## Open the prototype

[Download the feature branch](https://github.com/GotUrBack-Public/sandbox/archive/refs/heads/feature/data-management-library.zip), extract the ZIP, then open **prototype/index.html** in a recent browser. Keep the other files beside it. All images, fonts, styles and scripts are included. No package installation, server or login is needed.

The prototype starts in **Library** with 12 fictional datasets. Everything happens in the browser. It does not connect to the Python library or change anyone else's data.

## Try it

1. Search for **Water**, filter by **CSV** and switch to list view. Three datasets should remain.
2. Open **Alpine Lake Survey**. Edit the description, save, then restore version 1. The version history keeps both edits. Download retrieves the original file.
3. Make a collection in **Collections**. Open **Upload**, drop in a small sample file, choose the collection and add tags. Select **Upload files**. Check its count in Collections and its activity on the Dashboard.
4. In **Settings**, try Viewer permissions and check which actions are disabled. Switch back to Owner to edit files. Preferences control the start page, view, date format and motion.
5. Press `/` to search, `Tab` to move between controls and `Esc` to close a dialog or mobile menu.

## Demo limits

- Use sample files only. The limit is 20 MB per file and 50 MB total including the examples. Files and metadata stay in this browser using IndexedDB. If storage is unavailable, changes last for the current session only. Clearing site data can remove them.
- CSV and TSV previews show up to 20 sample rows and 30 columns. JSON arrays of records up to 2.5 MB also support a table preview. Text, Markdown and common images have basic previews. Other files can be downloaded.
- Version history tracks metadata such as the name, description, tags and collection. Roles simulate the interface and do not enforce access control.
- The [project license](../LICENSE) applies. Third-party notices are included for [Inter](assets/inter-license.txt) and [Lucide](assets/lucide-license.txt).

## Wireframes

[Open the seven screens and phone layout at full size](design/wireframes.svg)

![Dashboard, Library, Dataset detail, Upload, Collections, Search, Settings and mobile Library](design/wireframes.svg)

## Component sheet

[Open the palette, navigation, buttons, fields, cards, tables and feedback states](design/components.svg)

![Light blue and sand component sheet](design/components.svg)
