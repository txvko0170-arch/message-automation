// Safe bridge between the page (renderer) and the desktop shell.
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("omni", {
  isDesktop: true,
  platform: process.platform,
  electron: process.versions.electron,
  chrome: process.versions.chrome,
  clearPartition: (partition) => ipcRenderer.invoke("omni:clear-partition", partition)
});
