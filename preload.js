// Safe bridge between the page (renderer) and the desktop shell.
const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("omni", {
  isDesktop: true,
  platform: process.platform,
  electron: process.versions.electron,
  chrome: process.versions.chrome
});
