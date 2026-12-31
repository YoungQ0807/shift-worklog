'use strict';
const equipmentPhotos=HOST.photoUrls;
const copy={
"areaAdd":["＋ 新增区域","＋ Add area","＋ Dodaj oblast"],
"areaCreateTitle":["新增区域","Add area","Dodaj oblast"],
"areaAnchorSearch":["检索起始设备（编号或名称）","Search for the starting device by code or name","Pretražite početni uređaj po oznaci ili nazivu"],
"areaAnchorLabel":["从哪台设备开始划分区域？","Which device starts this area?","Od kog uređaja počinje oblast?"],
"areaScope":["将划入 {d} 台设备、{c} 条摄像头记录。下级已有独立区域的部分保留在原区域。","Includes {d} devices and {c} camera records. Separate areas farther down the branch stay in place.","Obuhvata uređaje ({d}) i zapise kamera ({c}). Zasebne oblasti niže u grani ostaju na svom mestu."],
"areaPickDevice":["请选择起始设备。","Choose a starting device.","Izaberite početni uređaj."],
"areaNoDevice":["没有匹配的设备","No matching devices","Nema odgovarajućih uređaja"],
"areaCreated":["已新增区域","Area added","Oblast je dodata"],
 "cancelled": [
  "已取消",
  "Cancelled",
  "Otkazano"
 ],
 "unchanged": [
  "没有修改",
  "No changes",
  "Nema izmena"
 ],
 "delFail": [
  "删除失败",
  "Delete failed",
  "Brisanje nije uspelo"
 ],
 "nodeSelected": [
  "已定位节点",
  "Node located",
  "Čvor je pronađen"
 ],
 "expanded": [
  "已展开",
  "Expanded",
  "Prošireno"
 ],
 "folded": [
  "已收起",
  "Collapsed",
  "Skupljeno"
 ],
 "languageSet": [
  "已切换为中文",
  "Switched to English",
  "Izabran je srpski jezik"
 ],
 "formNew": [
  "已打开新增表单",
  "New node form opened",
  "Otvoren je obrazac za novi čvor"
 ],
 "formEdit": [
  "已打开修改表单",
  "Edit form opened",
  "Otvoren je obrazac za izmenu"
 ],
 "choiceSet": [
  "已选择",
  "Selected",
  "Izabrano"
 ],
 "photoDeleted": [
  "照片已删除",
  "Photo removed",
  "Fotografija je obrisana"
 ],
 "photoOpen": [
  "已打开照片",
  "Photo opened",
  "Fotografija je otvorena"
 ],
 "photoClosed": [
  "已关闭照片",
  "Photo closed",
  "Fotografija je zatvorena"
 ],
 "pickPhoto": [
  "请选择照片",
  "Choose a photo",
  "Izaberite fotografiju"
 ],
 "pickBackup": [
  "请选择备份文件",
  "Choose a backup file",
  "Izaberite rezervnu kopiju"
 ],
 "backupStarted": [
  "备份已发起下载",
  "Backup download started",
  "Preuzimanje rezervne kopije je pokrenuto"
 ],
 "backupFailed": [
  "备份导出失败",
  "Backup export failed",
  "Izvoz rezervne kopije nije uspeo"
 ],
 "importDone": [
  "备份导入成功",
  "Backup imported",
  "Rezervna kopija je uvezena"
 ],
 "importFailed": [
  "备份导入失败",
  "Backup import failed",
  "Uvoz rezervne kopije nije uspeo"
 ],
 "previewOpen": [
  "已进入全屏视图",
  "Full-screen view opened",
  "Otvoren je prikaz preko celog ekrana"
 ],
 "previewClosed": [
  "已退出全屏视图",
  "Full-screen view closed",
  "Zatvoren je prikaz preko celog ekrana"
 ],
 "fullView": [
  "已显示全图",
  "Showing full drawing",
  "Prikazan je ceo crtež"
 ],
 "zoomLevel": [
  "图纸缩放",
  "Drawing zoom",
  "Uvećanje crteža"
 ],
 "areaLocated": [
  "已定位区域",
  "Area located",
  "Oblast je pronađena"
 ],
 "cadDownload": [
  "CAD 图纸已打包，已发起下载",
  "CAD package ready. Download started",
  "CAD paket je spreman. Preuzimanje je pokrenuto."
 ],
 "cadExportFail": [
  "CAD 图纸导出失败",
  "CAD export failed",
  "Izvoz CAD crteža nije uspeo"
 ],
 "bindFailed": [
  "原文件关联失败",
  "Could not link original file",
  "Povezivanje izvorne datoteke nije uspelo"
 ],
 "permissionDenied": [
  "未获得文件写入权限",
  "Write permission was not granted",
  "Dozvola za upis nije odobrena"
 ],
 "addedOK": [
  "新增成功",
  "Node added",
  "Čvor je dodat"
 ],
 "editOK": [
  "修改成功",
  "Changes applied",
  "Izmene su primenjene"
 ],
 "addError": [
  "新增失败",
  "Could not add node",
  "Dodavanje čvora nije uspelo"
 ],
 "editError": [
  "修改失败",
  "Could not apply changes",
  "Izmena nije uspela"
 ],
 "saveError": [
  "保存失败",
  "Save failed",
  "Čuvanje nije uspelo"
 ],
 "originalError": [
  "写回原 HTML 失败",
  "Original HTML was not updated",
  "Izvorna HTML datoteka nije ažurirana"
 ],
 "copyError": [
  "另存为失败",
  "Save as failed",
  "Čuvanje kopije nije uspelo"
 ],
 "undoError": [
  "撤回失败",
  "Undo failed",
  "Opoziv nije uspeo"
 ],
 "emptyUndo": [
  "本次打开期间没有可撤回的操作。",
  "There are no changes to undo in this session.",
  "U ovoj sesiji nema izmena za opoziv."
 ],
 "nameRequired": [
  "请填写名称。",
  "Enter a name.",
  "Unesite naziv."
 ],
 "ipInvalid": [
  "请输入有效的 IPv4 地址，或将 IP 留空。",
  "Enter a valid IPv4 address or leave it blank.",
  "Unesite ispravnu IPv4 adresu ili ostavite polje prazno."
 ],
 "photoAddedOK": [
  "照片新增成功",
  "Photos added",
  "Fotografije su dodate"
 ],
 "photoEditedOK": [
  "照片替换成功",
  "Photo replaced",
  "Fotografija je zamenjena"
 ],
 "photoChangeError": [
  "照片更新失败",
  "Photo update failed",
  "Ažuriranje fotografije nije uspelo"
 ],
 "undoChange": [
  "撤回",
  "Undo",
  "Opozovi"
 ],
 "confirmSave": [
  "保存",
  "Save",
  "Sačuvaj"
 ],
 "saveAs": [
  "另存为",
  "Save as",
  "Sačuvaj kao"
 ],
 "pendingSave": [
  "修改待保存。点「保存」允许写入后，之后会自动保存",
  "Unsaved changes. Select Save and allow access to turn on auto-save",
  "Nesačuvane izmene. Kliknite na Sačuvaj i dozvolite upis da bi se uključilo automatsko čuvanje"
 ],
 "confirmed": [
  "当前 HTML 已保存，可直接发送给同事",
  "Current HTML saved and ready to share",
  "Otvoreni HTML je sačuvan i spreman za slanje"
 ],
 "projectDownload": [
  "已发起含照片 HTML 下载，请保留下载的文件",
  "HTML download started. Keep the downloaded file with its photos.",
  "Preuzimanje HTML datoteke je pokrenuto. Sačuvajte preuzetu kopiju sa fotografijama."
 ],
 "projectSaveFailed": [
  "HTML 写入失败，草稿已保留。可重试或另存为。",
  "Could not write the HTML. Your draft is retained. Retry or export the project HTML.",
  "Upis u HTML nije uspeo. Radna verzija je sačuvana. Pokušajte ponovo ili izaberite „Sačuvaj kao”."
 ],
 "fileChanged": [
  "原文件已变化，请另存为以保留本次修改，或重新打开原文件。",
  "The original changed. Save a copy to keep your edits, or reopen the original.",
  "Izvorna datoteka je izmenjena. Sačuvajte svoje izmene kao kopiju ili ponovo otvorite izvornu datoteku."
 ],
 "directSave": [
  "直接写回当前 HTML",
  "Save directly to the open HTML",
  "Upiši izmene u otvorenu HTML datoteku"
 ],
 "saveOptions": [
  "保存设置",
  "Save settings",
  "Podešavanja čuvanja"
 ],
 "bindFile": [
  "关联当前 HTML",
  "Link current HTML",
  "Poveži otvorenu HTML datoteku"
 ],
 "boundFile": [
  "已关联",
  "Linked",
  "Datoteka je povezana"
 ],
 "localMode": [
  "先关联当前 HTML，即可直接保存",
  "Link the current HTML to enable direct saving",
  "Povežite otvoreni HTML da biste omogućili direktno čuvanje"
 ],
 "localSaved": [
  "已保存到此浏览器。另存为可生成含照片的 HTML。",
  "Saved in this browser. Use Save as for an HTML copy with photos.",
  "Sačuvano u ovom pregledaču. Za kopiju sa fotografijama izaberite „Sačuvaj kao”."
 ],
 "localOnly": [
  "已保存到此浏览器。重新关联当前 HTML 后可写回文件。",
  "Saved in this browser. Relink the current HTML to write to the file.",
  "Sačuvano u ovom pregledaču. Ponovo povežite HTML datoteku za upis izmena."
 ],
 "wrongFile": [
  "请选择当前打开的同一份 HTML。",
  "Select the HTML file currently open.",
  "Izaberite HTML datoteku koja je trenutno otvorena."
 ],
 "sameDestination": [
  "另存为请选择不同的文件。",
  "Choose a different file for the copy.",
  "Izaberite drugu datoteku za kopiju."
 ],
 "copyWritten": [
  "已另存含照片的 HTML 副本",
  "Saved a separate HTML copy with photos",
  "Sačuvana je zasebna HTML kopija sa fotografijama"
 ],
 "copyName": [
  "副本",
  "copy",
  "kopija"
 ],
 "projectWriting": [
  "正在保存含照片的 HTML…",
  "Saving HTML with embedded photos…",
  "Čuvanje HTML datoteke sa fotografijama…"
 ],
 "undone": [
  "已撤回上一步",
  "Last change undone",
  "Poslednja izmena je opozvana"
 ],
 "parentLookup": [
  "检索上级（编号、名称或 IP）",
  "Find parent by code, name or IP",
  "Pretraži nadređene čvorove po oznaci, nazivu ili IP adresi"
 ],
 "positionLookup": [
  "检索同级位置（编号、名称或 IP）",
  "Find sibling by code, name or IP",
  "Pretraži čvorove istog nivoa po oznaci, nazivu ili IP adresi"
 ],
 "noRelation": [
  "没有匹配项，当前选择已保留",
  "No matches. Current selection retained.",
  "Nema podudaranja. Prethodni izbor je zadržan."
 ],
 "applyEdit": [
  "应用修改",
  "Apply changes",
  "Primeni izmene"
 ],
 "newerChanges": [
  "另一个标签页已保存更新，请刷新后再修改。",
  "Another tab saved changes. Reload before editing.",
  "Izmene su već sačuvane u drugoj kartici. Osvežite stranicu pre uređivanja."
 ],
 "addPhoto": [
  "添加照片",
  "Add photos",
  "Dodaj fotografije"
 ],
 "replacePhoto": [
  "替换",
  "Replace",
  "Zameni"
 ],
 "deletePhoto": [
  "删除照片",
  "Delete photo",
  "Obriši fotografiju"
 ],
 "nodePhotos": [
  "本节点照片",
  "Node photos",
  "Fotografije čvora"
 ],
 "parentPhoto": [
  "所属设备照片",
  "Parent device photo",
  "Fotografije nadređenog uređaja"
 ],
 "viewOwner": [
  "管理所属设备",
  "Manage parent device",
  "Otvori nadređeni uređaj"
 ],
 "confirmRemovePhoto": [
  "删除此节点的这张照片？",
  "Delete this photo from this node?",
  "Obrisati ovu fotografiju sa čvora?"
 ],
 "photoWorking": [
  "正在处理照片…",
  "Processing photos…",
  "Obrada fotografija…"
 ],
 "photoSaved": [
  "照片已更新，点「保存」即可写入当前 HTML",
  "Photos updated. Select Save to include them in the open HTML.",
  "Fotografije su ažurirane. Kliknite na Sačuvaj da ih upišete u otvoreni HTML."
 ],
 "photoFailed": [
  "照片读取或保存失败，请检查文件及浏览器存储后重试。",
  "Could not read or save photos. Check the file and browser storage.",
  "Učitavanje ili čuvanje fotografija nije uspelo. Proverite datoteku i prostor u pregledaču."
 ],
 "mapTitle": [
  "网络拓扑图",
  "Network topology",
  "Topologija mreže"
 ],
 "fullscreen": [
  "全屏",
  "Full screen",
  "Ceo ekran"
 ],
 "areas": [
  "选择区域",
  "Select an area",
  "Izaberite oblast"
 ],
 "numDevices": [
  "设备",
  "devices",
  "uređaja"
 ],
 "numPhoto": [
  "照片",
  "photos",
  "fotografija"
 ],
 "numIp": [
  "IP 记录",
  "IP records",
  "IP zapisa"
 ],
 "previewDrawing": [
  "预览图纸",
  "Drawing preview",
  "Pregled crteža"
 ],
 "downloadDrawing": [
  "导出 CAD 图纸",
  "Export CAD drawing",
  "Izvezi CAD crtež"
 ],
 "fitDrawing": [
  "全图",
  "Fit drawing",
  "Ceo crtež"
 ],
 "focusDrawing": [
  "定位所选节点",
  "Locate selected node",
  "Pronađi izabrani čvor"
 ],
 "closeDrawing": [
  "关闭",
  "Close",
  "Zatvori"
 ],
 "zoomOut": [
  "缩小",
  "Zoom out",
  "Umanji"
 ],
 "zoomIn": [
  "放大",
  "Zoom in",
  "Uvećaj"
 ],
 "drawingHelp": [
  "点设备或区域名，右边打开详情。滚轮缩放，拖动平移。",
  "Click a device or area name to open its details. Scroll to zoom and drag to pan.",
  "Kliknite na uređaj ili naziv oblasti za detalje. Točkićem menjate uvećanje, a prevlačenjem pomerate crtež."
 ],
 "preparingCad": [
  "正在打包图纸和照片…",
  "Packaging the drawing and photos…",
  "Pakovanje crteža i fotografija…"
 ],
 "downloadedCad": [
  "已发起下载。解压后打开 DXF 即可查看图纸和照片。",
  "Download requested. Extract the ZIP and open the DXF to see the drawing and photos.",
  "Preuzimanje je pokrenuto. Raspakujte ZIP i otvorite DXF da biste videli crtež i fotografije."
 ],
 "downloadError": [
  "导出失败，可重新导出。",
  "Export failed. Please try again.",
  "Izvoz nije uspeo. Pokušajte ponovo."
 ],
 "chineseTitle": [
  "中文标题",
  "Chinese title",
  "Naziv na kineskom"
 ],
 "foreignTitle": [
  "外文标题（选填）",
  "Foreign-language title (optional)",
  "Naziv na stranom jeziku (opciono)"
 ],
 "photo": [
  "设备照片",
  "Equipment photo",
  "Fotografija uređaja"
 ],
 "closePhoto": [
  "关闭",
  "Close",
  "Zatvori"
 ],
 "title": [
  "视频监控拓扑",
  "Video Surveillance Topology",
  "Topologija video-nadzora"
 ],
 "subtitle": [
  "分支管理与设备定位",
  "Branch management and device lookup",
  "Upravljanje granama i pronalaženje uređaja"
 ],
 "find": [
  "查找",
  "Find",
  "Pronađi"
 ],
 "add": [
  "新增",
  "Add",
  "Dodaj"
 ],
 "edit": [
  "修改",
  "Edit",
  "Izmeni"
 ],
 "remove": [
  "删除",
  "Delete",
  "Obriši"
 ],
 "details": [
  "节点详情",
  "Node details",
  "Detalji čvora"
 ],
 "backup": [
  "导出备份",
  "Export backup",
  "Izvezi rezervnu kopiju"
 ],
 "restore": [
  "导入备份",
  "Import backup",
  "Uvezi rezervnu kopiju"
 ],
 "name": [
  "监控／分支名称",
  "Camera or branch name",
  "Naziv kamere ili grane"
 ],
 "ip": [
  "IP 地址",
  "IP address",
  "IP adresa"
 ],
 "parent": [
  "上级分支",
  "Parent branch",
  "Nadređeni čvor"
 ],
 "position": [
  "同级顺序",
  "Sibling order",
  "Redosled na istom nivou"
 ],
 "cancel": [
  "取消",
  "Cancel",
  "Otkaži"
 ],
 "save": [
  "保存",
  "Save",
  "Sačuvaj"
 ],
 "query": [
  "输入完整监控名称或 IP 地址",
  "Enter the full camera name or IP address",
  "Unesite ceo naziv kamere ili IP adresu"
 ],
 "root": [
  "顶层",
  "Top level",
  "Najviši nivo"
 ],
 "last": [
  "放到末尾",
  "Place at end",
  "Na kraj"
 ],
 "before": [
  "放在此节点之前",
  "Place before",
  "Ispred"
 ],
 "invalid": [
  "请输入节点名称和有效的 IPv4 地址（IP 可留空）。",
  "Enter a node name and a valid IPv4 address (IP is optional).",
  "Unesite naziv i ispravnu IPv4 adresu. IP adresa nije obavezna."
 ],
 "saved": [
  "已保存",
  "Saved",
  "Sačuvano"
 ],
 "deleted": [
  "已删除",
  "Deleted",
  "Obrisano"
 ],
 "noMatch": [
  "没有精确匹配",
  "No exact matches",
  "Nema tačnog podudaranja"
 ],
 "match": [
  "精确匹配",
  "Exact matches",
  "Tačna podudaranja"
 ],
 "confirmDelete": [
  "删除此节点及其全部下级？",
  "Delete this node and all its descendants?",
  "Obrisati ovaj čvor i sve njegove podređene čvorove?"
 ],
 "confirmImport": [
  "用备份替换当前拓扑？",
  "Replace the current topology with this backup?",
  "Zameniti trenutnu topologiju podacima iz rezervne kopije?"
 ],
 "badFile": [
  "无法读取有效的拓扑备份",
  "Could not read a valid topology backup",
  "Nije moguće učitati ispravnu rezervnu kopiju topologije"
 ],
 "storage": [
  "浏览器存储不可用，修改未保存。",
  "Browser storage is unavailable. Changes were not saved.",
  "Skladište pregledača nije dostupno. Izmene nisu sačuvane."
 ],
 "path": [
  "所在路径",
  "Path",
  "Putanja"
 ],
 "area": [
  "图纸区域",
  "Drawing area",
  "Oblast crteža"
 ],
 "code": [
  "图纸编号",
  "Drawing ID",
  "Oznaka na crtežu"
 ],
 "sourceName": [
  "图纸名称",
  "Name in drawing",
  "Naziv na crtežu"
 ],
 "children": [
  "直接下级",
  "Direct children",
  "Broj neposredno podređenih čvorova"
 ],
 "total": [
  "节点总数",
  "Total nodes",
  "Ukupan broj čvorova"
 ],
 "ready": [
  "可按完整名称或 IP 地址定位节点",
  "Find a node by full name or IP address",
  "Pronađite čvor po celom nazivu ili IP adresi"
 ],
 "help": [
  "使用说明",
  "User guide",
  "Uputstvo"
 ],
 "srTitle": [
  "塞尔维亚语标题（选填）",
  "Serbian title (optional)",
  "Naziv na srpskom (opciono)"
 ],
 "noWrite": [
  "此浏览器无法写回原文件。请用桌面版 Edge 或 Chrome 打开本地 HTML。",
  "This browser cannot write to the original. Open the local HTML in desktop Edge or Chrome.",
  "Ovaj pregledač ne može da upiše izmene. Otvorite lokalni HTML u pregledaču Edge ili Chrome na računaru."
 ],
 "accessNeeded": [
  "原文件尚未更新。请先点「关联当前 HTML」并允许写入，再点「保存」。",
  "Original file not updated. Select Link current HTML, allow writing, then select Save.",
  "Izvorna datoteka nije ažurirana. Izaberite „Poveži otvorenu HTML datoteku”, dozvolite upis, pa kliknite na „Sačuvaj”."
 ],
 "saveCancelled": [
  "已取消，当前 HTML 尚未写入",
  "Save cancelled. The current HTML was not updated.",
  "Čuvanje je otkazano. Otvoreni HTML nije ažuriran."
 ],
 "resumeWrite": [
  "允许写入",
  "Allow writing",
  "Dozvoli upis"
 ],
 "autoLinked": [
  "当前 HTML 已关联",
  "Current HTML linked",
  "Otvoreni HTML je povezan"
 ],
 "resumeNeeded": [
  "已记住当前 HTML。请点「允许写入」恢复直接保存。",
  "Current HTML remembered. Select Allow writing to resume direct saving.",
  "Otvoreni HTML je zapamćen. Kliknite na „Dozvoli upis” da nastavite direktno čuvanje."
 ],
 "downloadCurrent": [
  "已发起 HTML 下载。请发送下载记录中的新文件；原文件未覆盖。",
  "HTML download started. Share the new file from Downloads. The original was not overwritten.",
  "Preuzimanje HTML datoteke je pokrenuto. Pošaljite novu datoteku iz preuzimanja. Izvorna datoteka nije prepisana."
 ],
 "downloadTitle": [
  "下载包含照片与拓扑的当前版本",
  "Download the current topology with photos",
  "Preuzmite trenutnu topologiju sa fotografijama"
 ],
 "originalFileLabel": [
  "正在编辑的文件",
  "File being edited",
  "Datoteka koju uređujete"
 ],
 "firstSaveHint": [
  "待保存。首次请点「保存」并允许写入，之后的修改会自动保存；如提示选文件，请选择",
  "Unsaved edits. Select Save once and allow access; later edits save automatically. If prompted, choose",
  "Izmene čekaju čuvanje. Jednom kliknite na Sačuvaj i dozvolite upis; dalje se izmene čuvaju automatski. Ako se traži datoteka, izaberite"
 ],
 "autoSaving": [
  "正在自动保存…",
  "Auto-saving…",
  "Automatsko čuvanje…"
 ],
 "autoSaved": [
  "已自动保存",
  "Auto-saved",
  "Automatski sačuvano"
 ],
 "renameArea": [
  "区域改名",
  "Rename area",
  "Preimenuj oblast"
 ],
 "areaZh": [
  "中文区域名称",
  "Chinese area name",
  "Naziv oblasti na kineskom"
 ],
 "areaEnLabel": [
  "英文区域名称",
  "English area name",
  "Naziv oblasti na engleskom"
 ],
 "areaSrLabel": [
  "塞尔维亚语区域名称",
  "Serbian area name",
  "Naziv oblasti na srpskom"
 ],
 "areaPickFirst": [
  "请先选择要改名的区域",
  "Select an area to rename",
  "Izaberite oblast za preimenovanje"
 ],
 "areaNameTaken": [
  "已有同名区域，请换一个中文名称。",
  "This Chinese name is already in use. Choose another name.",
  "Ovaj kineski naziv već postoji. Izaberite drugi naziv."
 ],
 "areaRequired": [
  "请输入中文区域名称。",
  "Enter a Chinese area name.",
  "Unesite naziv oblasti na kineskom."
 ],
 "areaRenamed": [
  "区域名称已更新",
  "Area renamed",
  "Naziv oblasti je promenjen"
 ],
 "areaApply": [
  "应用",
  "Apply",
  "Primeni"
 ],
 "areaSettings": [
  "区域设置",
  "Area settings",
  "Podešavanja oblasti"
 ],
 "dissolveArea": [
  "撤销区域",
  "Remove area",
  "Ukloni oblast"
 ],
 "areaRemoved": [
  "区域已撤销",
  "Area removed",
  "Oblast je uklonjena"
 ],
 "confirmDissolve": [
  "撤销「{name}」区域？\n区域内的 {count} 个节点和原有接线都会保留。设备将跟随最近的上级区域；没有上级区域的设备显示为未分区。",
  "Remove the area “{name}”?\nAll {count} nodes and their connections will be kept. Devices inherit the nearest parent area. Devices without a parent area will be ungrouped.",
  "Ukloniti oblast „{name}”?\nSvih {count} čvorova i njihove veze ostaju sačuvani. Uređaji nasleđuju najbližu nadređenu oblast. Uređaji bez nadređene oblasti ostaju negrupisani."
 ]
};
const $=id=>document.getElementById(id);
const key=HOST.key; // 浏览器草稿：每个账号一份，存上服务器后和 .confirmed 一样
const ipOK=s=>/^(?:\d{1,3}\.){3}\d{1,3}$/.test(s)&&s.split('.').every(x=>Number(x)<=255);
const undoSteps=[];
let savedRevision=null,confirmedRevision=null,editorStart=null;
let projectWriting=false;
let data=globalThis.cadTopology||[],lang=HOST.lang,selected=null,editing=null,hits=[],status='ready';
try{const stored=localStorage.getItem(key);if(stored)data=validate(JSON.parse(stored));savedRevision=stored}catch{}
const initialRevision=JSON.stringify(data);
try{confirmedRevision=localStorage.getItem(key+'.confirmed')}catch{}
confirmedRevision??=initialRevision;
Object.assign(copy,{"below":["在下方新增设备","Add device below","Dodaj uređaj ispod"],"addIP":["添加 IP","Add IP","Dodaj IP"],"uplink":["上联设备","Uplink device","Nadređeni uređaj"],"none":["暂不连线","No connection yet","Bez veze za sada"],"sync":["同步与校准","Translate and review","Prevod i provera"],"retry":["重新同步","Sync again","Ponovi prevod"],"reviewed":["已校准","Reviewed","Provereno"],"pending":["待校准","Needs review","Za proveru"],"sourceLang":["原文","Source","Izvor"],"accept":["采用建议","Use suggestion","Primeni predlog"],"failed":["在线翻译暂不可用，可重试或手动填写。","Translation unavailable. Retry or enter the names manually.","Prevod nije dostupan. Pokušajte ponovo ili unesite nazive ručno."],"waitTranslate":["正在同步译名…","Translating…","Prevod je u toku…"],"needZh":["请补全中文名称后保存。","Complete the Chinese name before saving.","Dopunite kineski naziv pre čuvanja."],"under":["显示位置","Display position","Položaj na crtežu"],"pickCard":["请先选中设备卡片","Select a device card first","Prvo izaberite karticu uređaja"]});
Object.assign(copy,{locNotes:['位置和备注（选填）','Location and notes (optional)','Lokacija i napomene (opciono)'],locationText:['位置','Location','Lokacija'],noteText:['备注','Notes','Napomene']});
copy.newDevice=['新增设备','Add device','Dodaj uređaj'];
Object.assign(copy,{"newDevice":["＋ 新增设备","＋ Add device","＋ Dodaj uređaj"],"bundleSave":["保存设备","Save device","Sačuvaj uređaj"],"newArea":["＋ 新建区域","＋ Create area","＋ Nova oblast"],"ipRows":["IP 信息","IP entries","IP adrese"],"usage":["名称／用途","Name / purpose","Naziv / namena"],"ownIP":["设备本机 IP","Device IP","IP uređaja"],"moreIP":["＋ 再加一行","＋ Add row","＋ Dodaj red"],"photosInput":["选择图片","Choose photos","Izaberi slike"],"dropPhotos":["可拖入照片或在窗口内粘贴截图","Drop photos here or paste a screenshot in this window","Prevucite slike ovde ili nalepite snimak ekrana u ovaj prozor"],"childrenPick":["选择下级设备","Choose downstream devices","Izaberi podređene uređaje"],"childFind":["按编号或名称筛选","Filter by code or name","Filtriraj po oznaci ili nazivu"],"asParent":["设为上联","Use as uplink","Postavi kao nadređeni uređaj"],"inheritArea":["随上联区域","Inherit uplink area","Nasledi oblast nadređenog uređaja"],"ipNeeded":["请填写这一行的 IP，或移除该行。","Enter an IP address or remove the row.","Unesite IP adresu ili uklonite red."],"ipRepeat":["这个 IP 已在本设备的其他行使用。","This IP already appears on this device.","Ova IP adresa se već koristi na ovom uređaju."],"loopError":["所选上下级会形成循环，请调整连接。","These connections would form a cycle.","Izabrane veze bi napravile ciklus."],"busyPhotos":["正在读取图片…","Reading photos…","Učitavanje slika…"],"rowRemove":["移除","Remove","Ukloni"],"ipLang":["其他语言与校准","Other languages and review","Ostali jezici i provera"],"alreadyParent":["当前上联","Current uplink","Trenutno nadređeni"],"uplinkPick":["上联设备","Uplink device","Nadređeni uređaj"],"deviceName":["设备名称","Device name","Naziv uređaja"],"autoNum":["预计编号","Next number","Sledeća oznaka"],"belowAt":["插入位置","Placement","Mesto umetanja"],"belowSuffix":["下方","below","ispod"],"deviceChanged":["设备数据已更新，请重新打开表单。","Device data changed. Reopen the form.","Podaci su promenjeni. Ponovo otvorite obrazac."],"ipLegacy":["关联名称","Associated name","Povezani naziv"],"areaLocationHint":["区域与插入点不同，将在所选区域单独排列。","A different area places the card in that area.","Kartica će biti smeštena u izabranoj oblasti."],});
Object.assign(copy,{"moveCmd":["移动并重新连接","Move and reconnect","Premesti i ponovo poveži"],"moveAreaCmd":["移动整个区域","Move entire area","Premesti celu oblast"],"moveAreaTo":["目标区域","Destination area","Odredišna oblast"],"moveTargetLabel":["新上联","New uplink","Novi nadređeni uređaj"],"allMoveAreas":["所有区域","All areas","Sve oblasti"],"chooseMoveTarget":["选择新上联，或选定区域后选择「暂不连线」。","Select an uplink, or select an area and choose no connection.","Izaberite uređaj ili oblast pa opciju bez veze."],"moveMapPick":["在图上点选目标","Pick on map","Izaberi na crtežu"],"pickingMove":["点选目标设备或区域名称","Select a device or an area name","Izaberite uređaj ili naziv oblasti"],"moveReturn":["返回预览","Return to preview","Nazad na pregled"],"movePolicy":["区域归属","Area membership","Pripadnost oblasti"],"followArea":["跟随目标区域","Follow destination area","Prati odredišnu oblast"],"keepArea":["仅改接线，保留所属区域","Reconnect only; keep current area","Promeni vezu i zadrži oblast"],"moveScope":["随迁范围","Move scope","Obim premeštanja"],"wholeBranch":["设备及其下级","Device and descendants","Uređaj sa podređenim uređajima"],"onlyDevice":["仅移动本设备","This device only","Samo ovaj uređaj"],"leftParent":["原下级改接到","Reconnect former children to","Preveži prethodne podređene na"],"chooseLeft":["请选择原下级的去向","Choose where to reconnect former children","Izaberite vezu za prethodne podređene"],"moveEdges":["选择要改接的对外连接","Select external links to reconnect","Izaberite spoljne veze za promenu"],"pickEdges":["请至少选择一条对外连接。","Select at least one external link.","Izaberite najmanje jednu spoljnu vezu."],"moveAffected":["预览设备数","Devices in preview","Uređaji u pregledu"],"moveCrossings":["全图交叉点","Crossings in drawing","Ukrštanja na crtežu"],"routingFail":["未找到可通行的连线路径，请调整目标或顺序。","No clear route. Change the target or order.","Nema slobodne putanje. Promenite odredište ili redosled."],"ungroupedMove":["未分区","Unassigned","Bez oblasti"],"moveApply":["确认移动","Confirm move","Potvrdi premeštanje"],"movePreviewTitle":["移动预览","Move preview","Pregled premeštanja"],"moveList":["设备、区域及上联变化","Devices, areas and uplinks","Uređaji, oblasti i veze"],"movingFrom":["移动对象","Moving","Predmet premeštanja"]});
Object.assign(copy,{
 title:['监控视频拓扑图','Camera topology','Topologija video-nadzora'],mapTitle:['监控视频拓扑图','Camera topology','Topologija video-nadzora'],
 backup:['导出数据','Export data','Izvezi podatke'],restore:['导入数据','Import data','Uvezi podatke'],
 preparingData:['正在打包数据和照片…','Packing data and photos…','Priprema podataka i fotografija…'],
 backupStarted:['数据已导出','Data exported','Podaci su izvezeni'],backupFailed:['导出没有完成','Export did not finish','Izvoz nije završen'],
 empty:['当前没有设备。','There are no devices.','Nema uređaja.'],
 autoSaving:['正在保存…','Saving…','Čuvanje…'],autoSaved:['已保存','Saved','Sačuvano'],confirmed:['已保存到系统','Saved to the system','Sačuvano u sistemu'],
 directSave:['每次修改都会自动保存；点这里立即保存','Changes save automatically; click to save now','Izmene se čuvaju automatski; kliknite za čuvanje odmah'],
 saveOffline:['还没存上，修改留在这台电脑上，会自动再试。','Not saved yet. Your changes are kept on this computer and will be retried.','Još nije sačuvano. Izmene su na ovom računaru i pokušaće se ponovo.'],
 newerChanges:['别人已保存新版本，请先载入最新版本再修改。','Someone saved a newer version. Load it before editing.','Neko je sačuvao noviju verziju. Učitajte je pre izmena.'],
 readOnly:['只能查看，没有修改权限','View only: you do not have edit permission','Samo pregled: nemate pravo izmene'],
 failed:['翻译暂不可用，可以手动填写，或留空等系统补上。','Translation is unavailable. Fill it in by hand or leave it empty for the system to add.','Prevod nije dostupan. Unesite ručno ili ostavite prazno da sistem dopuni.']
});
const t=k=>copy[k][lang];
const projectDirty=()=>(savedRevision??initialRevision)!==confirmedRevision;
const formRevision=()=>JSON.stringify([bundleRevision(),deviceNames.snapshot(),...extraFields.map(f=>f.snapshot()),...['fullName','foreignTitle','srTitle','ip','parent','position'].map(id=>$(id).value)]);
const formDirty=()=>$('dialog').open&&editorStart!==formRevision();
const names=n=>[n.name,n.en,n.sr],branchSerbian=n=>n.sr||HOST.text(names(n),2)||n.en||n.name;
const areaTitle=(zh,en,sr,language=lang)=>language?[zh,en,sr][language]||HOST.text([zh,en,sr],language)||en||zh:zh;
function label(node){
 if(node.nameReview)return names(node)[lang]||HOST.text(names(node),lang)||node.name;
 if(!node.ip)return lang?names(node)[lang]||HOST.text(names(node),lang)||node.en||node.name:node.name;
 if(typeof node.sourceName==='string' && node.sourceName.trim())return node.sourceName;
 if(!node.en || node.en.trim()===node.name.trim())return node.name;
 return node.name+' / '+node.en;
}
function validate(nodes){
 if(!Array.isArray(nodes))throw Error();
 const map=new Map();
 for(const n of nodes){
  if(!n||typeof n.id!=='string'||!n.id||map.has(n.id)||typeof n.name!=='string'||!n.name.trim()||typeof n.en!=='string'||typeof n.ip!=='string'||(n.ip&&!ipOK(n.ip))||(n.parent!==null&&typeof n.parent!=='string'))throw Error();
  if(n.photoRefs!==undefined&&(!Array.isArray(n.photoRefs)||n.photoRefs.some(id=>typeof id!=='string'||!(/^(?:D\d+|p-[0-9a-f-]{36})$/i.test(id)))||new Set(n.photoRefs).size!==n.photoRefs.length))throw Error();
  map.set(n.id,n);
 }
 const verified=new Set();
 for(const n of nodes){
  const chain=new Set();let id=n.id;
  while(id!==null&&!verified.has(id)){if(chain.has(id)||!map.has(id))throw Error();chain.add(id);id=map.get(id).parent}
  for(const item of chain)verified.add(item);
 }
 return nodes;
}
function indexes(){
 const map=new Map(),groups=new Map();
 for(const n of data){map.set(n.id,n);if(!groups.has(n.parent))groups.set(n.parent,[]);groups.get(n.parent).push(n)}
 return {map,groups}
}
function path(id,map){const result=[];for(let n=map.get(id);n;n=map.get(n.parent))result.unshift(n);return result}
function branch(id,groups){
 const result=new Set(),pending=[id];
 while(pending.length){const next=pending.pop();result.add(next);for(const child of groups.get(next)||[])pending.push(child.id)}
 return result;
}
function el(tag,value){const item=document.createElement(tag);if(value!==undefined)item.textContent=value;return item}
function button(value,fn,cls){const item=el('button',value);item.type='button';item.onclick=fn;if(cls)item.className=cls;return item}
function locateFromButton(id,reveal=false){
 locate(id,reveal);notifyAction(true,'nodeSelected',label(indexes().map.get(id)));
}
function locate(id,reveal=false){
 selected=id;
 render();
 if(id&&boundsByNode.has(id)){applyView(boundsByNode.get(id));if(reveal)svg.scrollIntoView({block:'nearest'})}
}
// 照片存在服务器上，编号不变内容就不变；刚加的先用本机的图
const customPhotos=new Map();
function photoRefs(n){return n.photoRefs??[]}
function photoSrc(id){return customPhotos.get(id)?.src??equipmentPhotos[id]}
function photoThumb(id){return customPhotos.get(id)?.src??HOST.photoThumbs[id]??equipmentPhotos[id]+'&thumb=1'}
function photoInfo(id){return customPhotos.get(id)??drawingPhotos[id]}
function usedPhotoIds(nodes){return new Set(nodes.flatMap(photoRefs))}
let photoRequest=null,photoBusy=false;
async function writeAssets(records){for(const r of records)await HOST.uploadPhoto(r.id,r.src)}
function discardAssets(){} // 服务器上的照片不删：撤回和历史版本还要用
function newAssetId(){return 'p-'+crypto.randomUUID()}
async function readPhoto(file){
 const url=URL.createObjectURL(file),image=new Image();image.src=url;
 try{
  await image.decode();
  const scale=Math.min(1,2400/Math.max(image.naturalWidth,image.naturalHeight));
  const canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(image.naturalWidth*scale));canvas.height=Math.max(1,Math.round(image.naturalHeight*scale));
  const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(image,0,0,canvas.width,canvas.height);
  const id=newAssetId();const src=canvas.toDataURL('image/jpeg',0.9);
  if(!src.startsWith('data:image/jpeg;base64,'))throw Error('JPEG');
  return {id,file:id+'.jpg',width:canvas.width,height:canvas.height,src};
 }finally{URL.revokeObjectURL(url)}
}
function choosePhoto(owner,replaceId=null){
 if(photoBusy)return;
 photoRequest={owner:owner.id,replaceId};const picker=$('photoFile');
 picker.value='';picker.multiple=!replaceId;notifyAction(null,'pickPhoto');picker.click();
}
function removePhoto(owner,id){
 if(photoBusy)return;
 if(!confirm(t('confirmRemovePhoto')+' '+label(owner))){notifyAction(null,'cancelled');return}
 const next=data.map(n=>n.id===owner.id?{...n,photoRefs:photoRefs(n).filter(ref=>ref!==id)}:n);
 if(save(next,'photoSaved')){render();notifyAction(true,'photoDeleted',label(owner))}else notifyAction(false,'delFail',t(status));
}
$('photoFile').onchange=async()=>{
 const request=photoRequest,files=[...$('photoFile').files];$('photoFile').value='';
 if(!request||!files.length||photoBusy)return;photoBusy=true;status='photoWorking';render();
 try{
  const records=[];
  for(const file of files)records.push(await readPhoto(file));
  await writeAssets(records);
  const owner=indexes().map.get(request.owner);
  if(!owner)throw Error('Node removed');
  const refs=[...photoRefs(owner)];
  if(request.replaceId){const i=refs.indexOf(request.replaceId);if(i<0)throw Error('Photo removed');refs.splice(i,1,records[0].id)}
  else refs.push(...records.map(r=>r.id));
  for(const r of records)customPhotos.set(r.id,r);
  if(!save(data.map(n=>n.id===owner.id?{...n,photoRefs:refs}:n),'photoSaved'))void discardAssets(records.map(r=>r.id));
 }catch{status='photoFailed'}finally{photoBusy=false;render();
  if(status==='photoSaved')notifyAction(true,request.replaceId?'photoEditedOK':'photoAddedOK');
  else notifyAction(false,'photoChangeError',t(status));
 }
};
function gallery(n,map){
 const own=photoRefs(n),parent=path(n.parent,map).reverse().find(item=>item.code||photoRefs(item).length);
 const owner=own.length?n:parent&&photoRefs(parent).length?parent:null;
 const wrap=el('section');wrap.className='asset-gallery';
 const add=button(t('addPhoto'),()=>n.code?quickDevice(n,'photo'):choosePhoto(n),'add-photo');add.disabled=photoBusy;
 const head=el('div');head.className='gallery-head';head.append(el('strong',t('nodePhotos')+' · '+own.length),add);wrap.append(head);
 if(!owner)return wrap;
 const refs=photoRefs(owner);
 if(owner!==n)wrap.append(el('small',t('parentPhoto')+' · '+label(owner)));
 for(const [i,id] of refs.entries()){
  const figure=el('figure'),preview=button('',()=>showPhoto(owner,id),'photo-preview'),img=el('img');
  img.alt=label(owner)+' · '+(i+1);img.loading='lazy';img.src=photoThumb(id);preview.append(img);figure.append(preview);
  const caption=el('figcaption');caption.append(el('span',(i+1)+' / '+refs.length));
  if(owner===n){
   const edit=button(t('replacePhoto'),()=>choosePhoto(n,id)),remove=button(t('deletePhoto'),()=>removePhoto(n,id),'danger');
   edit.disabled=remove.disabled=photoBusy;caption.append(edit,remove);
  }else caption.append(button(t('viewOwner'),()=>locateFromButton(owner.id,true)));
  figure.append(caption);wrap.append(figure);
 }
 return wrap;
}
function showPhoto(owner,id=photoRefs(owner)[0]){
 const picture=$('largePhoto');
 picture.onload=()=>{if($('photoDialog').open)notifyAction(true,'photoOpen',label(owner))};
 picture.onerror=()=>{if($('photoDialog').open)notifyAction(false,'photoFailed')};
 picture.src=photoSrc(id);picture.alt=label(owner);
 $('photoTitle').textContent=t('photo')+' · '+label(owner);
 $('closePhoto').textContent=t('closePhoto');$('photoDialog').showModal();
}
$('closePhoto').onclick=()=>{$('photoDialog').close();notifyAction(true,'photoClosed')};
$('photoDialog').addEventListener('close',()=>$('largePhoto').removeAttribute('src'));
function render(){
 exportNotice(exportState);document.documentElement.lang=['zh-CN','en','sr-Latn'][lang];document.title=t('title');
 document.querySelectorAll('[data-t]').forEach(n=>n.textContent=t(n.dataset.t));
 $('addRegion').disabled=projectWriting||photoBusy||!data.length;$('add').disabled=photoBusy||projectWriting;
 $('undoChange').disabled=!undoSteps.length||photoBusy||!HOST.canEdit;
 $('confirmSave').disabled=photoBusy||projectWriting||!HOST.canEdit;
 $('confirmSave').title=t('directSave');
 showSaveState();
 $('query').placeholder=t('query');$('query').setAttribute('aria-label',t('query'));
 $('status').textContent=['ready','saved','undone'].includes(status)||status==='match'&&hits.length<2?'':t(status)+(status==='match'?' '+hits.length:'');
 const {map,groups}=indexes();
 const n=map.get(selected),detail=$('detail');$('edit').disabled=$('remove').disabled=!n;
 if(n){
  const dl=el('dl');
  for(const [field,value] of [['name',label(n)],['ip',n.ip],['path',path(n.id,map).map(label).join(' / ')],['children',(groups.get(n.id)||[]).length]])dl.append(el('dt',t(field)),el('dd',value===''?'—':value));
  const owner=path(n.id,map).reverse().find(node=>node.area||node.areaStop);
  for(const [field,value] of [['code',n.code],['area',owner&&areaTitle(owner.area,owner.areaEn,owner.areaSr)]])if(value)dl.append(el('dt',t(field)),el('dd',value));
  for(const k of ['locationText','noteText']){const v=n[k]?.values;if(v?.some(Boolean))dl.append(el('dt',t(k)),el('dd',v[lang]||HOST.text(v,lang)||v.find(Boolean)))}
   detail.replaceChildren(dl);
  detail.prepend(gallery(n,map));
   if(!window.renderPanel&&n.code)detail.prepend(button(t('addIP'),()=>quickDevice(n,'ip')));
 }
 if(window.renderPanel)renderPanel(n,detail,map,groups);
 if(drawnData!==data||drawnLang!==lang)drawPreview();else refreshMapSelection();
 const anchor=selectedDevice();$('moveDevice').disabled=!anchor||projectWriting||photoBusy;
  $('below').disabled=photoBusy||projectWriting;
  $('below').hidden=!$('drawingDialog').open;$('below').textContent=t('newDevice');
  $('below').title=anchor?anchor.code:t('newDevice');
  const results=$('results');results.replaceChildren();
 if(hits.length>1)for(const id of hits){const n=map.get(id);results.append(button(path(id,map).map(label).join(' / ')+(n.ip?' · '+n.ip:''),()=>locateFromButton(id,true)))}
}
function save(next,message,undoing=false){
 if(!HOST.canEdit||HOST.conflict){status=HOST.canEdit?'newerChanges':'readOnly';notifyAction(false,status);return false}
 if(window.mbGuard?.())return false;
 if(!undoing&&window.camAbsorb)next=camAbsorb(next);
 if(!undoing){const was=indexes().map;next=next.map(n=>{const o=was.get(n.id);if(!n.cable||!o||o.parent===n.parent||o.cable!==n.cable)return n;const {cable,...rest}=n;return rest})} // 换了上联，手动选的线缆类型作废
 try{
  if(localStorage.getItem(key)!==savedRevision){status='newerChanges';render();return false}
  const maxUsed=Math.max(deviceMaximum(),maxCode(next));
  if(maxUsed>Number(localStorage.getItem(key+'.maxDevice')||0))localStorage.setItem(key+'.maxDevice',String(maxUsed));
  const encoded=JSON.stringify(next);
  if(localStorage.getItem(key+'.confirmed')===null)localStorage.setItem(key+'.confirmed',confirmedRevision);
  localStorage.setItem(key,encoded);savedRevision=encoded;
 }catch{status='storage';render();return false}
 const previous=usedPhotoIds(data),keep=usedPhotoIds(next);
 if(undoing)undoSteps.pop();
 else{
  undoSteps.push({nodes:data,selected});
  if(undoSteps.length>30)for(const id of usedPhotoIds(undoSteps.shift().nodes))previous.add(id);
 }
 data=next;status=message;hits=[];scheduleAutoSave();
 void discardAssets([...previous].filter(id=>!keep.has(id)));return true;
}
// 每次修改后自动存到服务器。连续修改合在一起存；断网时草稿留在浏览器里，隔一会儿再试
let autoSaveTimer=0,lastAutoSave='',saving=null,saveFailed='',retryWait=0;
function scheduleAutoSave(delay=700){clearTimeout(autoSaveTimer);autoSaveTimer=setTimeout(()=>void sendToServer(),delay)}
function showSaveState(){
 $('draftState').textContent=!HOST.canEdit?HOST.offlineNote()||t('readOnly'):projectDirty()?(HOST.conflict?t('newerChanges'):saveFailed===true?t('saveOffline'):saveFailed?t('saveFailed')+' '+saveFailed:t('autoSaving')):lastAutoSave?t('autoSaved')+' '+lastAutoSave:'';
}
function sendToServer(){
 if(saving)return saving.then(()=>projectDirty()&&!saveFailed?sendToServer():!projectDirty());
 if(!projectDirty())return Promise.resolve(true);
 if(HOST.conflict)return Promise.resolve(false);
 clearTimeout(autoSaveTimer);const revision=savedRevision;
 saving=(async()=>{
  try{
   if(localStorage.getItem(key)!==revision){HOST.showConflict();return}
   await HOST.put(JSON.parse(revision),deviceMaximum());
   localStorage.setItem(key+'.confirmed',revision);confirmedRevision=revision;saveFailed='';retryWait=0;
   lastAutoSave=new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit'});
   if(projectDirty())scheduleAutoSave();
  }catch(e){
   saveFailed=e.status?e.message:true;
   if(e.status===409)HOST.showConflict();
   else if(!e.status||e.status>=500){retryWait=Math.min(60000,(retryWait||2500)*2);scheduleAutoSave(retryWait)}
  }
 })().finally(()=>{saving=null;showSaveState()});
 showSaveState();
 return saving.then(()=>!projectDirty());
}
async function confirmProject(){
 if(window.mbPreviewing){window.mbGuard();return}
 if(!HOST.canEdit){notifyAction(false,'readOnly');return}
 const ok=await sendToServer();status=ok?'confirmed':'saveFailed';render();
 notifyAction(ok,status,ok?'':HOST.conflict?t('newerChanges'):t('saveOffline'));
}
addEventListener('online',()=>scheduleAutoSave(200));
let toastTimer;
function clearToast(){clearTimeout(toastTimer);document.querySelector('.action-toast')?.remove()}
function notifyAction(ok,message,detail=''){
 clearToast();
 const toast=el('div');toast.className='action-toast';toast.dataset.kind=ok===null?'info':ok?'success':'error';
 toast.setAttribute('role',ok===false?'alert':'status');toast.setAttribute('aria-atomic','true');
 const mark=el('span',ok===null?'i':ok?'✓':'✕');mark.className='mark';mark.setAttribute('aria-hidden','true');
 const parent=document.querySelector('dialog[open]')||document.body;
 if(typeof toast.showPopover==='function')toast.setAttribute('popover','manual');
 parent.append(toast);if(toast.hasAttribute('popover'))toast.showPopover();
 const copy=el('div');copy.className='toast-copy';copy.append(el('div',t(message)));
 if(detail){const detailLine=el('div',detail);detailLine.className='toast-detail';copy.append(detailLine)}
 toast.append(mark,copy);
 toastTimer=setTimeout(clearToast,ok===false?6000:ok===null?1400:2400);
}
function undoChange(){
 if(photoBusy||$('dialog').open)return;
 if(!undoSteps.length){notifyAction(false,'undoError',t('emptyUndo'));return}
 const step=undoSteps.at(-1);
 if(save(step.nodes,'undone',true)){
  selected=step.selected;
  render();notifyAction(true,'undone');
 }else notifyAction(false,'undoError',t(status));
}
$('undoChange').onclick=undoChange;$('confirmSave').onclick=()=>confirmProject();$('history').onclick=()=>{if(!uxBusy()&&!window.mbGuard())void HOST.openHistory()};
function option(value,text){const item=el('option',text);item.value=value;return item}
function relationLabel(n){return [n.code,label(n),n.ip].filter(Boolean).join(' · ')}
function clearLookup(id){
 $(id+'Search').value='';const list=$(id+'List');list.replaceChildren();list.hidden=true;
}
function lookup(id){
 const input=$(id+'Search'),list=$(id+'List'),select=$(id),query=fzTokens(input.value);
 list.replaceChildren();list.hidden=!query.length;if(!query.length)return;
 const {map}=indexes(),matches=fzRank([...select.options].map(opt=>({opt,n:map.get(opt.value)})),({opt,n})=>n?[n.code,label(n),n.name,n.en,n.sr,n.sourceName,n.ip]:[opt.text],query).map(r=>r.it);
 if(!matches.length)list.append(el('small',t('noRelation')));
 for(const {opt,n} of matches){
  const owner=n&&map.get(n.parent),text=n?relationLabel(n)+(owner?'　‹ '+relationLabel(owner):''):opt.text;
  list.append(button(text,()=>{
   select.value=opt.value;select.dispatchEvent(new Event('change'));clearLookup(id);select.focus();notifyAction(true,'choiceSet',opt.text.trim());
  }));
 }
}
for(const id of ['parent','position']){
 const input=$(id+'Search');
 input.oninput=()=>lookup(id);
 input.onkeydown=e=>{
  if(!['ArrowDown','Enter'].includes(e.key))return;
  e.preventDefault();const first=$(id+'List').querySelector('button');
  if(e.key==='ArrowDown')first?.focus();else first?.click();
 };
}
function positions(before=''){
 clearLookup('position');
 const parent=$('parent').value||null, select=$('position');select.replaceChildren(option('',t('last')));
 for(const n of data)if(n.parent===parent&&!n.pool&&!n.areaSlot&&n.id!==editing)select.append(option(n.id,t('before')+' · '+relationLabel(n)));
 select.value=before;
}
let bundle=null;
const NEW_AREA='::create-area::';
function bundleRevision(){
 if(!bundle)return null;
 return [bundle.rows.map(row=>[row.id,row.address.value,...row.fields.map(f=>f.value),row.translator?.snapshot()]),
  bundle.photos,[...bundle.children].sort(),$('deviceArea').value,...['inlineZh','inlineEn','inlineSr'].map(id=>$(id).value),$('inlinePlant').value,$('inlineRow').value,inlineNames.snapshot()];
}
function quickDevice(n,part){
 if(projectWriting||photoBusy)return;showEditor(n);
 if(part==='ip'){const row=bundle.rows.find(r=>!r.old&&!r.address.value)||addIpRow();row.address.focus()}
 else{$('pickFiles').focus();$('bundleFiles').click()}
}
function rowCaption(caption,input){const label=el('label',caption);label.append(input);return label}
function addIpRow(old=null,own=false){
 const b=bundle,line=el('div'),id=old?.id||crypto.randomUUID(),addr=el('input'),fields=[],row={line,id,old,own,address:addr,fields};
 line.className='ip-row';addr.value=old?.ip||'';addr.placeholder='192.168.1.10';addr.autocomplete='off';
 const foreign=el('details'),holder=el('section'),ids=[];
 foreign.append(el('summary',t('ipLang')));
 if(own){line.append(el('strong',t('ownIP')))}
 else{
  for(let i=0;i<3;i++){
   const input=el('input');input.id='ip-'+id+'-'+i;input.value=[old?.name,old?.en,old?.sr][i]||'';fields.push(input);ids.push(input.id);
   const caption=rowCaption(i?languageNames[i]:t('usage'),input);(i?foreign:line).append(caption);
  }
 }
 line.append(rowCaption(t('ip'),addr),button(t('rowRemove'),()=>{
  if(old&&photoRefs(old).length&&!own&&!confirm(t('confirmDelete')))return;
  b.rows=b.rows.filter(r=>r!==row);line.remove();if(!b.rows.length)addIpRow();
 }));
 if(!own){holder.id='review-'+id;foreign.append(holder);line.append(foreign)}
 if(!old&&!own&&window.camForm){row.cam=camForm(()=>addr.value.trim(),()=>b.rows.filter(r=>r!==row&&r.cam&&r.address.value.trim()).map(r=>({...r.cam.value(),ip:r.address.value.trim()})));line.append(row.cam.box);
  addr.onchange=()=>{const p=camPoolOf(addr.value.trim());if(p){if(!fields[0].value.trim()&&camNamed(p))fields[0].value=label(p);row.cam.prefill(p)}else row.cam.refresh()}}
 $('ipRows').append(line);b.rows.push(row);
 if(!own){
  row.translator=translationEditor(holder.id,ids,false);
  row.translator.start(old?.nameReview);
 }
 return row;
}
function drawPhotos(){
 const b=bundle;if(!b)return;
 $('photoTiles').replaceChildren();
 b.photos.forEach((id,i)=>{
  const box=el('figure'),img=el('img');img.src=b.records.get(id)?.src||photoSrc(id)||'';img.alt=t('nodePhotos')+' '+(i+1);
  box.append(img,button(t('rowRemove'),()=>{b.photos=b.photos.filter(k=>k!==id);b.records.delete(id);drawPhotos()}));$('photoTiles').append(box);
 });
 $('photoMsg').textContent=b.reading?t('busyPhotos'):b.photoError?t('photoFailed'):'';
 $('commitDevice').disabled=!!b.reading||b.saving;
}
async function stagePhotos(files){
 const b=bundle;if(!b||b.saving||!files.length)return;
 b.reading++;b.photoError=false;drawPhotos();
 try{
  const batch=[];for(const file of files)batch.push(await readPhoto(file));
  if(bundle!==b)return;
  for(const record of batch){b.records.set(record.id,record);b.photos.push(record.id)}
 }catch{b.photoError=true}finally{b.reading--;if(bundle===b)drawPhotos()}
}
function showChildOptions(){
 const b=bundle,{map}=indexes(),options=data.filter(n=>n.code&&n.id!==editing);
 const upstream=new Set(path($('parent').value,map).map(n=>n.id)),list=$('childOptions');list.replaceChildren();
 // 勾选过的一直排在最上面，换了筛选词也看得见
 const mine=options.filter(n=>b.children.has(n.id)),rest=fzRank(options,n=>[n.code,label(n),n.name,n.en,n.sr,n.ip],$('childFilter').value).map(r=>r.it).filter(n=>!b.children.has(n.id)),head=el('p');
 head.className='cam-head';const tally=()=>{head.textContent=uxFill(t('childPicked'),{n:options.filter(n=>b.children.has(n.id)).length})};tally();list.append(head);
 for(const n of [...mine,...rest]){
  const owner=map.get(n.parent);
  const check=el('input');check.type='checkbox';check.checked=b.children.has(n.id);check.disabled=upstream.has(n.id)&&!check.checked;
  check.onchange=()=>{if(check.checked)b.children.add(n.id);else b.children.delete(n.id);caption.classList.toggle('on',check.checked);tally()};
  const desc=relationLabel(n)+(owner?' · '+t('alreadyParent')+' '+(owner.code||label(owner)):'');
  const caption=el('label');caption.classList.toggle('on',check.checked);caption.append(check,document.createTextNode(desc));list.append(caption);
 }
}
function areaChoice(){
 const create=$('deviceArea').value===NEW_AREA;$('inlineArea').hidden=!create;
 const b=bundle;
 $('areaPlacement').textContent=b?.anchorArea&&$('deviceArea').value&&$('deviceArea').value!==b.anchorArea?t('areaLocationHint'):'';
}
function prepareBundle(n,anchor,enabled){
 $('dialog').classList.toggle('bundle',enabled);$('singleIp').hidden=enabled;
 
 $('commitDevice').textContent=t(enabled?'bundleSave':'applyEdit');$('commitDevice').dataset.t=enabled?'bundleSave':'applyEdit';$('commitDevice').disabled=false;
 $('useAnchorWrap').hidden=!anchor;bundle=null;
 $('ipRows').replaceChildren();$('photoTiles').replaceChildren();$('childOptions').replaceChildren();
 if(!enabled)return;
 const {map,groups}=indexes(),children=(groups.get(n?.id)||[]).filter(c=>c.code).map(c=>c.id);
 const getArea=id=>path(id,map).reverse().find(x=>x.area||x.areaStop);
 const initialArea=getArea(n?.id||anchor?.id);
 bundle={base:data,rows:[],photos:n?[...photoRefs(n)]:[],records:new Map(),reading:0,photoError:false,saving:false,
  initialChildren:new Set(children),children:new Set(children),anchorArea:anchor?initialArea?.area:'',initialArea:initialArea?.area||'',initialEntryIds:new Set()};
 $('deviceSummary').textContent=(n?n.code:t('autoNum')+' D'+(deviceMaximum()+1))+(anchor?'　·　'+t('belowAt')+' ↓ '+anchor.code:'');
 $('deviceArea').replaceChildren(option('',t('inheritArea')));
 const areas=new Map(data.filter(x=>x.area).map(x=>[x.area,x]));
 for(const [key,owner] of areas)$('deviceArea').append(option(key,areaTitle(key,owner.areaEn,owner.areaSr)));
 $('deviceArea').append(option(NEW_AREA,t('newArea')));$('deviceArea').value=initialArea?.area||'';
 for(const id of ['inlineZh','inlineEn','inlineSr'])$(id).value='';
 $('inlinePlant').value='';$('inlineRow').value=ROW_AUX;inlineNames.start();areaChoice();$('useAnchor').checked=false;$('useAnchorText').textContent=(anchor?.code||'')+' · '+t('asParent');
 if(n){
  if(n.ip)addIpRow(n,true);
  function addExisting(parent){
   for(const c of groups.get(parent)||[]){
    if(c.code)continue;
    if(c.ip&&!groups.has(c.id)){addIpRow(c);bundle.initialEntryIds.add(c.id)}
    else if(!c.ip)addExisting(c.id);
   }
  }
  addExisting(n.id);
 }
 if(!bundle.rows.length)addIpRow();
 $('bundleFiles').value='';$('childPick').open=false;$('childFilter').value='';$('childFilter').placeholder=t('childFind');showChildOptions();drawPhotos();
}
function applyBundle(next,node){
 const b=bundle,entries=new Map(),fresh=[],seen=new Set(),rows=b.rows;
 const selection=$('deviceArea').value;let area;
 if(selection===NEW_AREA){
  const names=['inlineZh','inlineEn','inlineSr'].map(id=>$(id).value.trim());
  if(!names[0]){editorError('needZh');$('inlineZh').focus();return}
  if(data.some(n=>n.area&&normalize(n.area)===normalize(names[0]))){editorError('areaNameTaken');return}
  if(!$('inlinePlant').value){editorError('plantAsk');$('inlinePlant').focus();return}
  area={area:names[0],areaEn:names[1],areaSr:names[2],areaReview:inlineNames.state(),areaPlant:$('inlinePlant').value,areaRow:$('inlineRow').value};
 }else if(selection){area=data.find(n=>n.area===selection)}
 if(!editing||selection!==b.initialArea||b.changedUplink){
  for(const k of ['area','areaEn','areaSr','areaReview','areaPlant','areaRow']){delete node[k];if(area&&area[k]!==undefined)node[k]=area[k]}
 }
 node.photoRefs=[...b.photos];node.ip='';
 for(const row of rows){
  const addr=row.address.value.trim(),values=row.fields.map(f=>f.value.trim());
  if(!addr&&!values.some(Boolean)&&!row.old)continue;
  if(!ipOK(addr)){editorError(addr?'ipInvalid':'ipNeeded');row.address.focus();return}
  if(seen.has(addr)&&(!row.old||addr!==row.old.ip||rows.some(r=>r!==row&&r.address.value.trim()===addr&&r.old?.ip!==addr))){editorError('ipRepeat');row.address.focus();return}
  seen.add(addr);
  if(row.own){node.ip=addr;continue}
  if(row.cam&&!row.cam.check()){editorError('camTaken');$('error').textContent=row.cam.box.querySelector('.cam-warn').textContent;row.cam.ch.focus();return}
  const original=row.old,sameNames=original&&!row.translator.changed;
  const entry={...original,id:row.id,parent:original?.parent||node.id,ip:addr,...row.cam?.value()};row.cam?.done();
  if(!sameNames){[entry.name,entry.en,entry.sr]=values;entry.name||=addr;entry.nameReview=row.translator.state();delete entry.sourceName}
  if(original)entries.set(row.id,entry);else fresh.push(entry);
 }
 const updated=next.filter(n=>!b.initialEntryIds.has(n.id)||entries.has(n.id)).map(n=>{
  if(entries.has(n.id))return entries.get(n.id);
  if(b.children.has(n.id)&&!b.initialChildren.has(n.id))return {...n,parent:node.id};
  if(!b.children.has(n.id)&&b.initialChildren.has(n.id))return {...n,parent:null};
  return n;
 }).concat(fresh);
 try{return validate(updated)}catch{editorError('loopError')}
}
$('moreIP').onclick=()=>addIpRow().fields[0].focus();
$('childFilter').oninput=showChildOptions;$('deviceArea').onchange=areaChoice;
$('useAnchor').onchange=()=>{$('parent').value=$('useAnchor').checked?insertBelow:'';$('parent').dispatchEvent(new Event('change'))};
$('pickFiles').onclick=()=>$('bundleFiles').click();
$('bundleFiles').onchange=()=>{const files=Array.from($('bundleFiles').files);$('bundleFiles').value='';void stagePhotos(files)};
$('photoDrop').ondragover=e=>{e.preventDefault();$('photoDrop').classList.add('over')};
$('photoDrop').ondragleave=()=>$('photoDrop').classList.remove('over');
$('photoDrop').ondrop=e=>{e.preventDefault();$('photoDrop').classList.remove('over');void stagePhotos(Array.from(e.dataTransfer.files))};
$('editor').addEventListener('paste',e=>{const files=Array.from(e.clipboardData?.items||[]).filter(i=>i.kind==='file'&&i.type.startsWith('image/')).map(i=>i.getAsFile()).filter(Boolean);if(bundle&&files.length){e.preventDefault();void stagePhotos(files)}});
$('dialog').addEventListener('cancel',e=>{if(bundle?.saving)e.preventDefault()});
$('dialog').addEventListener('close',()=>{if(!$('dialog').open){bundle=null;$('ipRows').replaceChildren();$('photoTiles').replaceChildren()}});

let insertBelow=null,addingDevice=false;
function maxCode(nodes){return nodes.reduce((max,n)=>Math.max(max,...[n.code,n.id].map(x=>Number(/^D(\d+)$/i.exec(x||'')?.[1]||0))),0)}
function deviceMaximum(){return Math.max(maxCode(data),Number(localStorage.getItem(key+'.maxDevice'))||0)}
function selectedDevice(){return path(selected,indexes().map).reverse().find(n=>n.code)}
function openBelow(id){if(!projectWriting&&!photoBusy)showEditor(null,id,true)}
$('below').onclick=()=>{const n=selectedDevice();openBelow(n?.id||null)};
function showEditor(n,anchorId=null,deviceMode=false){
 if(projectWriting||photoBusy)return;
 addingDevice=deviceMode;
 editing=n?.id||null;insertBelow=anchorId;
 const {map,groups}=indexes(),anchor=map.get(anchorId);
 clearToast();$('formTitle').textContent=deviceMode?t('newDevice'):n?.code?t('edit')+' · '+n.code:t(n?'edit':'addIP');
 $('fullName').value=n?.name||'';$('foreignTitle').value=n?.en||'';$('srTitle').value=n?.sr||'';
 $('foreignTitleField').hidden=$('srField').hidden=false;
 $('editNameLabel').textContent='中文';$('fullName').required=false;
 $('ip').required=!n&&!deviceMode;$('ip').value=n?.ip||'';$('error').textContent='';
 deviceNames.start(n?.nameReview);
 $('extraDetails').open=false;for(const field of extraFields)field.start(n);
 $('positionFields').hidden=!!anchor||deviceMode;
 const forbidden=n?branch(n.id,groups):new Set(),parent=$('parent');
 parent.previousElementSibling.previousElementSibling.previousElementSibling.textContent=t(anchor||deviceMode||n?.code?'uplink':'parent');
 parent.replaceChildren(option('',t(anchor?'none':'root')));
 function list(id,depth){for(const item of groups.get(id)||[]){if(item.pool||item.areaSlot||forbidden.has(item.id))continue;if(!(anchor||deviceMode||n?.code)||item.code||item.id===n?.parent)parent.append(option(item.id,'　'.repeat(depth)+relationLabel(item)));list(item.id,depth+1)}}
 list(null,0);parent.value=anchor?'':(n?n.parent:(selectedDevice()?.id||selected))||'';
 const siblings=n?groups.get(n.parent):[];positions(n?siblings[siblings.findIndex(x=>x.id===n.id)+1]?.id||'':'');
 for(const [id,k] of [['parent','parentLookup'],['position','positionLookup']]){
  clearLookup(id);$(id+'Search').placeholder=t(k);$(id+'Search').setAttribute('aria-label',t(k));
 }
 prepareBundle(n,anchor,deviceMode||!!n?.code);editorStart=formRevision();$('dialog').showModal();$('fullName').focus();notifyAction(null,n?'formEdit':'formNew');
}
$('parent').onchange=()=>{positions();if(bundle){if(editing){bundle.changedUplink=true;$('deviceArea').value=moveIndex(data).area($('parent').value)?.area||'';areaChoice()}$('useAnchor').checked=!!insertBelow&&$('parent').value===insertBelow;showChildOptions()}};$('cancel').onclick=()=>{$('dialog').close();notifyAction(null,'cancelled')};
$('add').onclick=()=>openBelow(selectedDevice()?.id||null);$('edit').onclick=()=>showEditor(indexes().map.get(selected));
function editorError(reason){
 $('error').textContent=t(reason);notifyAction(false,editing?'editError':'addError',t(reason));
}
$('editor').addEventListener('invalid',e=>{
 if(e.target===$('fullName')){e.preventDefault();editorError('nameRequired');e.target.focus()}
},true);
$('editor').onsubmit=async e=>{
 e.preventDefault();
 const b=bundle;if(projectWriting||photoBusy||b&&(b.saving||b.reading))return;if(b&&b.base!==data){editorError('deviceChanged');return}
 if(editing&&!formDirty()){$('dialog').close();notifyAction(null,'unchanged');return}
 const name=$('fullName').value.trim(),ip=$('ip').value.trim();
 if(!name){$('error').textContent=t('needZh');return}
  if(!name||(ip&&!ipOK(ip))){editorError(!name?'nameRequired':'ipInvalid');$(!name?'fullName':'ip').focus();return}
 const previous=indexes().map.get(editing), anchor=indexes().map.get(insertBelow);
 const id=editing||(addingDevice?'D'+(deviceMaximum()+1):crypto.randomUUID());
 const node={...previous,id,name,en:$('foreignTitle').value.trim(),sr:$('srTitle').value.trim(),ip,parent:$('parent').value||null};
 if(addingDevice)node.code=id;
 if(anchor)node.below=anchor.id;
 for(const f of extraFields){const value=f.value();if(value)node[f.key]=value;else delete node[f.key]}
 if(!previous||deviceNames.changed){node.nameReview=deviceNames.state();delete node.sourceName}
 else if(b){for(const k of ['name','en','sr']){if(previous[k]===undefined)delete node[k];else node[k]=previous[k]}}
 const {map:allNodes,groups:allChildren}=indexes();
 const regionOf=id=>path(id,allNodes).reverse().find(n=>n.area||n.areaStop);
 const oldRegion=previous&&regionOf(previous.id),oldParentRegion=previous&&regionOf(previous.parent),newRegion=regionOf(node.parent);
 const changes=new Map();
 const displayArea=anchor?regionOf(anchor.id):newRegion;
 if(!previous&&displayArea){node.area=displayArea.area;node.areaEn=displayArea.areaEn;node.areaSr=displayArea.areaSr;for(const k of ['areaPlant','areaRow'])if(displayArea[k])node[k]=displayArea[k]}
 if(anchor){const prior=data.find(n=>n.below===anchor.id);if(prior)changes.set(prior.id,{...prior,below:node.id})}
 if(previous&&!node.below&&previous.parent!==node.parent&&newRegion&&oldRegion?.area!==newRegion.area&&oldRegion?.area===oldParentRegion?.area){
  const plant={areaPlant:areaPlant(newRegion.area),areaRow:areaRow(newRegion.area)};
  Object.assign(node,{area:newRegion.area,areaEn:newRegion.areaEn,areaSr:newRegion.areaSr},plant);
  const moveMembers=id=>{for(const child of allChildren.get(id)||[]){
   if(child.area&&child.area!==oldRegion?.area)continue;
   changes.set(child.id,{...child,area:newRegion.area,areaEn:newRegion.areaEn,areaSr:newRegion.areaSr,...plant});moveMembers(child.id);
  }};moveMembers(node.id);
 }
 const next=data.filter(n=>n.id!==node.id).map(n=>changes.get(n.id)||n),before=next.findIndex(n=>n.id===$('position').value);
 next.splice(before<0?next.length:before,0,node);
 let staged=next;
 if(b){staged=applyBundle(next,node);if(!staged)return;
  const ix=moveIndex(data),changes=new Map();
  const reparented=staged.filter(n=>n.code&&ix.map.has(n.id)&&n.parent!==ix.map.get(n.id).parent);
  for(const n of reparented){
   const to=staged.find(x=>x.id===n.parent),owner=n.id===editing&&$('deviceArea').value?node:to?.area?to:ix.area(to?.id);
   try{
    const plan=movePlan(data,{id:n.id,parent:ix.map.has(n.parent)?n.parent:null,destOwner:owner,edges:[]});
    for(const [id,updated] of plan.edits){
     const fields={...changes.get(id)};
     for(const k of ['below','placementUnder','area','areaEn','areaSr','areaReview','areaPlant','areaRow','areaStop'])if(updated[k]!==ix.map.get(id)[k]||id===n.id)fields[k]=updated[k];
     changes.set(id,fields);
    }
   }catch(e){editorError(copy[e.message]?e.message:'loopError');return}
  }
  staged=staged.map(n=>{if(!changes.has(n.id))return n;const result={...n,...changes.get(n.id)};for(const k of Object.keys(changes.get(n.id)))if(result[k]===undefined)delete result[k];return result});
 }
 const records=b?[...b.records.values()]:[];
 if(b){b.saving=true;$('editor').inert=true;$('commitDevice').disabled=true}
 let committed=false;
 try{
  if(records.length){await writeAssets(records);for(const record of records)customPhotos.set(record.id,record)}
  const persist=()=>{if(b&&b.base!==data){editorError('deviceChanged');return false}return save(staged,'saved')};
  committed=navigator.locks?await navigator.locks.request(key+'.device-save',persist):persist();
  if(!committed){if(status!=='saved')editorError(status);return}
  $('editor').inert=false;$('commitDevice').disabled=false;$('dialog').close();locate(node.id,true);
  notifyAction(true,previous?'editOK':'addedOK',label(node));
 }catch{editorError('storage')}finally{
  if(!committed&&records.length)void discardAssets(records.map(r=>r.id));
  if(b){b.saving=false;$('editor').inert=false;$('commitDevice').disabled=false}
 }
};
$('remove').onclick=()=>{
 const {map,groups}=indexes(), n=map.get(selected);
 if(!n)return;
 if(!confirm(window.uxReady?deleteMessage(n):t('confirmDelete'))){notifyAction(null,'cancelled');return}
 const ids=branch(n.id,groups);
 const remaining=data.filter(node=>!ids.has(node.id)).map(node=>{
   if(!ids.has(node.below))return node;
   let prior=map.get(node.below);const seen=new Set();
   while(prior&&ids.has(prior.id)&&!seen.has(prior.id)){seen.add(prior.id);prior=map.get(prior.below)}
   return {...node,below:prior&&!ids.has(prior.id)?prior.id:null};
  });
  if(save(remaining,'deleted')){if(n.code){selected=null;render()}else locate(n.parent);notifyAction(true,'deleted',label(n))}
 else notifyAction(false,'delFail',t(status));
};
const normalize=s=>s.trim().normalize('NFC').toLowerCase();
$('search').onsubmit=e=>{
 e.preventDefault();const q=normalize($('query').value).replace(/^d0*(\d+)$/,'d$1');
 hits=q?data.filter(n=>[label(n),n.name,n.en,n.sr,n.ip,n.code,(n.code?n.code+' '+n.name:''),(n.code?n.code+' '+label(n):'')].some(value=>typeof value==='string'&&normalize(value).replace(/^d0*(\d+)$/,'d$1')===q)).map(n=>n.id):[];
 status=hits.length?'match':q?'noMatch':'ready';if(hits.length)locate(hits[0],true);else render();
 notifyAction(hits.length?true:q?false:null,hits.length?'match':q?'noMatch':'query',hits.length?String(hits.length):'');
};
// 安卓 App 里没存成会抛错，后面的「已导出」就不提示
async function downloadFile(blob,name){
 let save;try{save=window.top.__wrSave}catch{}
 if(save)return save(blob,name); // 安卓 App 里由外层页面存（frontend/src/saveFile.js）
 const url=URL.createObjectURL(blob),link=el('a');link.href=url;link.download=name;document.body.append(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(url),60000);
}
async function photoBytes(id,src=photoSrc(id)){const r=await fetch(src);if(!r.ok)throw Error('photo '+id);return new Uint8Array(await r.arrayBuffer())}
const jpegUrl=bytes=>{let text='';for(let i=0;i<bytes.length;i+=32768)text+=String.fromCharCode(...bytes.subarray(i,i+32768));return 'data:image/jpeg;base64,'+btoa(text)};
// 整份数据：节点、照片、后台翻译好的译名都在里面，导入空系统后和现在一样
async function wholeData(){
 const nodes=data,photos={};
 for(const id of usedPhotoIds(nodes))photos[id]={width:photoInfo(id).width,height:photoInfo(id).height,src:jpegUrl(await photoBytes(id))};
 return {version:2,nodes,photos,deviceMax:deviceMaximum(),texts:HOST.texts};
}
async function exportFile(ext,type,make,done,kind){
 if(photoBusy)return;photoBusy=true;render();notifyAction(null,'preparingData');
 try{
  await HOST.transfer(kind);
  const day=new Date(),name='camera-topology-'+[day.getFullYear(),day.getMonth()+1,day.getDate()].map(x=>String(x).padStart(2,'0')).join('')+ext;
  await downloadFile(new Blob([await make(await wholeData())],{type}),name);notifyAction(true,done,name);
 }catch(e){console.error(e);notifyAction(false,'backupFailed')}finally{photoBusy=false;render()}
}
// kind：camera_backup = 保存冲突时下载自己没存上的修改，编辑的人都能存
const exportData=(kind='camera_json')=>exportFile('.json','application/json',d=>JSON.stringify(d),'backupStarted',kind);
// 离线查看版：一个 HTML，不联网也能看全部设备、IP 和照片，只能看不能改（用户 2026-12-24）
const exportHtml=()=>exportFile('.html','text/html',async d=>{
 for(const id of Object.keys(d.photos))d.photos[id].thumb=jpegUrl(await photoBytes(id,photoThumb(id)));
 return HOST.offlineHtml(d);
},'htmlSaved','camera_html');
$('saveHtml').onclick=()=>{if(!window.mbGuard())void exportHtml()};
$('backup').onclick=()=>{if(!window.mbGuard())void exportData()};
$('restore').onclick=()=>{if(!uxBusy()&&!window.mbGuard())$('file').click()};
for(const id of ['file','photoFile'])$(id).addEventListener('cancel',()=>notifyAction(null,'cancelled'));
for(const summary of document.querySelectorAll('details > summary'))summary.addEventListener('click',()=>{
 notifyAction(true,summary.parentElement.open?'folded':'expanded',summary.textContent.trim());
});
$('file').onchange=()=>{const file=$('file').files[0];$('file').value='';if(file)void HOST.importFile(file)};

const drawingTemplate="0\r\nSECTION\r\n2\r\nHEADER\r\n9\r\n$ACADVER\r\n1\r\nAC1032\r\n9\r\n$ACADMAINTVER\r\n90\r\n4\r\n9\r\n$DWGCODEPAGE\r\n3\r\nANSI_1252\r\n9\r\n$LASTSAVEDBY\r\n1\r\n-\r\n9\r\n$REQUIREDVERSIONS\r\n160\r\n0\r\n9\r\n$INSBASE\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$EXTMIN\r\n10\r\n0\r\n20\r\n@@YMIN@@\r\n30\r\n0\r\n9\r\n$EXTMAX\r\n10\r\n@@XMAX@@\r\n20\r\n8\r\n30\r\n0\r\n9\r\n$LIMMIN\r\n10\r\n0.0\r\n20\r\n0.0\r\n9\r\n$LIMMAX\r\n10\r\n420.0\r\n20\r\n297.0\r\n9\r\n$ORTHOMODE\r\n70\r\n0\r\n9\r\n$REGENMODE\r\n70\r\n1\r\n9\r\n$FILLMODE\r\n70\r\n1\r\n9\r\n$QTEXTMODE\r\n70\r\n0\r\n9\r\n$MIRRTEXT\r\n70\r\n0\r\n9\r\n$LTSCALE\r\n40\r\n1.0\r\n9\r\n$ATTMODE\r\n70\r\n1\r\n9\r\n$TEXTSIZE\r\n40\r\n2.5\r\n9\r\n$TRACEWID\r\n40\r\n1.0\r\n9\r\n$TEXTSTYLE\r\n7\r\nStandard\r\n9\r\n$CLAYER\r\n8\r\n0\r\n9\r\n$CELTYPE\r\n6\r\nByLayer\r\n9\r\n$CECOLOR\r\n62\r\n256\r\n9\r\n$CELTSCALE\r\n40\r\n1.0\r\n9\r\n$DISPSILH\r\n70\r\n0\r\n9\r\n$DIMSCALE\r\n40\r\n1.0\r\n9\r\n$DIMASZ\r\n40\r\n2.5\r\n9\r\n$DIMEXO\r\n40\r\n0.625\r\n9\r\n$DIMDLI\r\n40\r\n3.75\r\n9\r\n$DIMRND\r\n40\r\n0.0\r\n9\r\n$DIMDLE\r\n40\r\n0.0\r\n9\r\n$DIMEXE\r\n40\r\n1.25\r\n9\r\n$DIMTP\r\n40\r\n0.0\r\n9\r\n$DIMTM\r\n40\r\n0.0\r\n9\r\n$DIMTXT\r\n40\r\n2.5\r\n9\r\n$DIMCEN\r\n40\r\n2.5\r\n9\r\n$DIMTSZ\r\n40\r\n0.0\r\n9\r\n$DIMTOL\r\n70\r\n0\r\n9\r\n$DIMLIM\r\n70\r\n0\r\n9\r\n$DIMTIH\r\n70\r\n0\r\n9\r\n$DIMTOH\r\n70\r\n0\r\n9\r\n$DIMSE1\r\n70\r\n0\r\n9\r\n$DIMSE2\r\n70\r\n0\r\n9\r\n$DIMTAD\r\n70\r\n1\r\n9\r\n$DIMZIN\r\n70\r\n8\r\n9\r\n$DIMBLK\r\n1\r\n\r\n9\r\n$DIMASO\r\n70\r\n1\r\n9\r\n$DIMSHO\r\n70\r\n1\r\n9\r\n$DIMPOST\r\n1\r\n\r\n9\r\n$DIMAPOST\r\n1\r\n\r\n9\r\n$DIMALT\r\n70\r\n0\r\n9\r\n$DIMALTD\r\n70\r\n3\r\n9\r\n$DIMALTF\r\n40\r\n0.03937007874016\r\n9\r\n$DIMLFAC\r\n40\r\n1.0\r\n9\r\n$DIMTOFL\r\n70\r\n1\r\n9\r\n$DIMTVP\r\n40\r\n0.0\r\n9\r\n$DIMTIX\r\n70\r\n0\r\n9\r\n$DIMSOXD\r\n70\r\n0\r\n9\r\n$DIMSAH\r\n70\r\n0\r\n9\r\n$DIMBLK1\r\n1\r\n\r\n9\r\n$DIMBLK2\r\n1\r\n\r\n9\r\n$DIMSTYLE\r\n2\r\nISO-25\r\n9\r\n$DIMCLRD\r\n70\r\n0\r\n9\r\n$DIMCLRE\r\n70\r\n0\r\n9\r\n$DIMCLRT\r\n70\r\n0\r\n9\r\n$DIMTFAC\r\n40\r\n1.0\r\n9\r\n$DIMGAP\r\n40\r\n0.625\r\n9\r\n$DIMJUST\r\n70\r\n0\r\n9\r\n$DIMSD1\r\n70\r\n0\r\n9\r\n$DIMSD2\r\n70\r\n0\r\n9\r\n$DIMTOLJ\r\n70\r\n0\r\n9\r\n$DIMTZIN\r\n70\r\n8\r\n9\r\n$DIMALTZ\r\n70\r\n0\r\n9\r\n$DIMALTTZ\r\n70\r\n0\r\n9\r\n$DIMUPT\r\n70\r\n0\r\n9\r\n$DIMDEC\r\n70\r\n2\r\n9\r\n$DIMTDEC\r\n70\r\n2\r\n9\r\n$DIMALTU\r\n70\r\n2\r\n9\r\n$DIMALTTD\r\n70\r\n3\r\n9\r\n$DIMTXSTY\r\n7\r\nStandard\r\n9\r\n$DIMAUNIT\r\n70\r\n0\r\n9\r\n$DIMADEC\r\n70\r\n0\r\n9\r\n$DIMALTRND\r\n40\r\n0.0\r\n9\r\n$DIMAZIN\r\n70\r\n0\r\n9\r\n$DIMDSEP\r\n70\r\n46\r\n9\r\n$DIMATFIT\r\n70\r\n3\r\n9\r\n$DIMFRAC\r\n70\r\n0\r\n9\r\n$DIMLDRBLK\r\n1\r\n\r\n9\r\n$DIMLUNIT\r\n70\r\n2\r\n9\r\n$DIMLWD\r\n70\r\n-2\r\n9\r\n$DIMLWE\r\n70\r\n-2\r\n9\r\n$DIMTMOVE\r\n70\r\n0\r\n9\r\n$DIMFXL\r\n40\r\n1.0\r\n9\r\n$DIMFXLON\r\n70\r\n0\r\n9\r\n$DIMJOGANG\r\n40\r\n0.7853981633974483\r\n9\r\n$DIMTFILL\r\n70\r\n0\r\n9\r\n$DIMTFILLCLR\r\n70\r\n0\r\n9\r\n$DIMARCSYM\r\n70\r\n0\r\n9\r\n$DIMLTYPE\r\n6\r\n\r\n9\r\n$DIMLTEX1\r\n6\r\n\r\n9\r\n$DIMLTEX2\r\n6\r\n\r\n9\r\n$DIMTXTDIRECTION\r\n70\r\n0\r\n9\r\n$LUNITS\r\n70\r\n2\r\n9\r\n$LUPREC\r\n70\r\n4\r\n9\r\n$SKETCHINC\r\n40\r\n1.0\r\n9\r\n$FILLETRAD\r\n40\r\n0.0\r\n9\r\n$AUNITS\r\n70\r\n0\r\n9\r\n$AUPREC\r\n70\r\n0\r\n9\r\n$MENU\r\n1\r\n\r\n9\r\n$ELEVATION\r\n40\r\n0.0\r\n9\r\n$PELEVATION\r\n40\r\n0.0\r\n9\r\n$THICKNESS\r\n40\r\n0.0\r\n9\r\n$LIMCHECK\r\n70\r\n0\r\n9\r\n$CHAMFERA\r\n40\r\n0.0\r\n9\r\n$CHAMFERB\r\n40\r\n0.0\r\n9\r\n$CHAMFERC\r\n40\r\n0.0\r\n9\r\n$CHAMFERD\r\n40\r\n0.0\r\n9\r\n$SKPOLY\r\n70\r\n0\r\n9\r\n$TDCREATE\r\n40\r\n2461363.605468657\r\n9\r\n$TDUCREATE\r\n40\r\n2461363.563801991\r\n9\r\n$TDUPDATE\r\n40\r\n2461363.605490949\r\n9\r\n$TDUUPDATE\r\n40\r\n2461363.563824282\r\n9\r\n$TDINDWG\r\n40\r\n0.000022407\r\n9\r\n$TDUSRTIMER\r\n40\r\n0.000022407\r\n9\r\n$USRTIMER\r\n70\r\n1\r\n9\r\n$ANGBASE\r\n50\r\n0.0\r\n9\r\n$ANGDIR\r\n70\r\n0\r\n9\r\n$PDMODE\r\n70\r\n0\r\n9\r\n$PDSIZE\r\n40\r\n0.0\r\n9\r\n$PLINEWID\r\n40\r\n0.0\r\n9\r\n$SPLFRAME\r\n70\r\n0\r\n9\r\n$SPLINETYPE\r\n70\r\n6\r\n9\r\n$SPLINESEGS\r\n70\r\n8\r\n9\r\n$HANDSEED\r\n5\r\n@@NEXT_HANDLE@@\r\n9\r\n$SURFTAB1\r\n70\r\n6\r\n9\r\n$SURFTAB2\r\n70\r\n6\r\n9\r\n$SURFTYPE\r\n70\r\n6\r\n9\r\n$SURFU\r\n70\r\n6\r\n9\r\n$SURFV\r\n70\r\n6\r\n9\r\n$UCSBASE\r\n2\r\n\r\n9\r\n$UCSNAME\r\n2\r\n\r\n9\r\n$UCSORG\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$UCSXDIR\r\n10\r\n1.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$UCSYDIR\r\n10\r\n0.0\r\n20\r\n1.0\r\n30\r\n0.0\r\n9\r\n$UCSORTHOREF\r\n2\r\n\r\n9\r\n$UCSORTHOVIEW\r\n70\r\n0\r\n9\r\n$UCSORGTOP\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$UCSORGBOTTOM\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$UCSORGLEFT\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$UCSORGRIGHT\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$UCSORGFRONT\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$UCSORGBACK\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSBASE\r\n2\r\n\r\n9\r\n$PUCSNAME\r\n2\r\n\r\n9\r\n$PUCSORG\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSXDIR\r\n10\r\n1.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSYDIR\r\n10\r\n0.0\r\n20\r\n1.0\r\n30\r\n0.0\r\n9\r\n$PUCSORTHOREF\r\n2\r\n\r\n9\r\n$PUCSORTHOVIEW\r\n70\r\n0\r\n9\r\n$PUCSORGTOP\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSORGBOTTOM\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSORGLEFT\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSORGRIGHT\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSORGFRONT\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PUCSORGBACK\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$USERI1\r\n70\r\n0\r\n9\r\n$USERI2\r\n70\r\n0\r\n9\r\n$USERI3\r\n70\r\n0\r\n9\r\n$USERI4\r\n70\r\n0\r\n9\r\n$USERI5\r\n70\r\n0\r\n9\r\n$USERR1\r\n40\r\n0.0\r\n9\r\n$USERR2\r\n40\r\n0.0\r\n9\r\n$USERR3\r\n40\r\n0.0\r\n9\r\n$USERR4\r\n40\r\n0.0\r\n9\r\n$USERR5\r\n40\r\n0.0\r\n9\r\n$WORLDVIEW\r\n70\r\n1\r\n9\r\n$SHADEDGE\r\n70\r\n3\r\n9\r\n$SHADEDIF\r\n70\r\n70\r\n9\r\n$TILEMODE\r\n70\r\n1\r\n9\r\n$MAXACTVP\r\n70\r\n64\r\n9\r\n$PINSBASE\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n9\r\n$PLIMCHECK\r\n70\r\n0\r\n9\r\n$PEXTMIN\r\n10\r\n1.000000000000000E+20\r\n20\r\n1.000000000000000E+20\r\n30\r\n1.000000000000000E+20\r\n9\r\n$PEXTMAX\r\n10\r\n-1.000000000000000E+20\r\n20\r\n-1.000000000000000E+20\r\n30\r\n-1.000000000000000E+20\r\n9\r\n$PLIMMIN\r\n10\r\n0.0\r\n20\r\n0.0\r\n9\r\n$PLIMMAX\r\n10\r\n420.0\r\n20\r\n297.0\r\n9\r\n$UNITMODE\r\n70\r\n0\r\n9\r\n$VISRETAIN\r\n70\r\n1\r\n9\r\n$PLINEGEN\r\n70\r\n0\r\n9\r\n$PSLTSCALE\r\n70\r\n1\r\n9\r\n$TREEDEPTH\r\n70\r\n3020\r\n9\r\n$CMLSTYLE\r\n2\r\nStandard\r\n9\r\n$CMLJUST\r\n70\r\n0\r\n9\r\n$CMLSCALE\r\n40\r\n20.0\r\n9\r\n$PROXYGRAPHICS\r\n70\r\n1\r\n9\r\n$MEASUREMENT\r\n70\r\n1\r\n9\r\n$CELWEIGHT\r\n370\r\n-1\r\n9\r\n$ENDCAPS\r\n280\r\n0\r\n9\r\n$JOINSTYLE\r\n280\r\n0\r\n9\r\n$LWDISPLAY\r\n290\r\n0\r\n9\r\n$INSUNITS\r\n70\r\n4\r\n9\r\n$HYPERLINKBASE\r\n1\r\n\r\n9\r\n$STYLESHEET\r\n1\r\n\r\n9\r\n$XEDIT\r\n290\r\n1\r\n9\r\n$CEPSNTYPE\r\n380\r\n0\r\n9\r\n$PSTYLEMODE\r\n290\r\n1\r\n9\r\n$FINGERPRINTGUID\r\n2\r\n{971DB7A6-1CB2-4264-9573-5AAD98C720F7}\r\n9\r\n$VERSIONGUID\r\n2\r\n{B13C034E-3D6D-4723-8CBD-1B90565EFB62}\r\n9\r\n$EXTNAMES\r\n290\r\n1\r\n9\r\n$PSVPSCALE\r\n40\r\n0.0\r\n9\r\n$OLESTARTUP\r\n290\r\n0\r\n9\r\n$SORTENTS\r\n280\r\n127\r\n9\r\n$INDEXCTL\r\n280\r\n0\r\n9\r\n$HIDETEXT\r\n280\r\n1\r\n9\r\n$XCLIPFRAME\r\n280\r\n2\r\n9\r\n$HALOGAP\r\n280\r\n0\r\n9\r\n$OBSCOLOR\r\n70\r\n257\r\n9\r\n$OBSLTYPE\r\n280\r\n0\r\n9\r\n$INTERSECTIONDISPLAY\r\n280\r\n0\r\n9\r\n$INTERSECTIONCOLOR\r\n70\r\n257\r\n9\r\n$DIMASSOC\r\n280\r\n2\r\n9\r\n$PROJECTNAME\r\n1\r\n\r\n9\r\n$CAMERADISPLAY\r\n290\r\n0\r\n9\r\n$LENSLENGTH\r\n40\r\n50.0\r\n9\r\n$CAMERAHEIGHT\r\n40\r\n0.0\r\n9\r\n$STEPSPERSEC\r\n40\r\n2.0\r\n9\r\n$STEPSIZE\r\n40\r\n6.0\r\n9\r\n$3DDWFPREC\r\n40\r\n2.0\r\n9\r\n$PSOLWIDTH\r\n40\r\n0.25\r\n9\r\n$PSOLHEIGHT\r\n40\r\n4.0\r\n9\r\n$LOFTANG1\r\n40\r\n1.570796326794896\r\n9\r\n$LOFTANG2\r\n40\r\n1.570796326794896\r\n9\r\n$LOFTMAG1\r\n40\r\n0.0\r\n9\r\n$LOFTMAG2\r\n40\r\n0.0\r\n9\r\n$LOFTPARAM\r\n70\r\n7\r\n9\r\n$LOFTNORMALS\r\n280\r\n1\r\n9\r\n$LATITUDE\r\n40\r\n0.0\r\n9\r\n$LONGITUDE\r\n40\r\n0.0\r\n9\r\n$NORTHDIRECTION\r\n40\r\n0.0\r\n9\r\n$TIMEZONE\r\n70\r\n-8000\r\n9\r\n$LIGHTGLYPHDISPLAY\r\n280\r\n1\r\n9\r\n$TILEMODELIGHTSYNCH\r\n280\r\n1\r\n9\r\n$CMATERIAL\r\n347\r\n1D\r\n9\r\n$SOLIDHIST\r\n280\r\n0\r\n9\r\n$SHOWHIST\r\n280\r\n1\r\n9\r\n$DWFFRAME\r\n280\r\n2\r\n9\r\n$DGNFRAME\r\n280\r\n0\r\n9\r\n$REALWORLDSCALE\r\n290\r\n1\r\n9\r\n$INTERFERECOLOR\r\n62\r\n1\r\n9\r\n$CSHADOW\r\n280\r\n0\r\n9\r\n$SHADOWPLANELOCATION\r\n40\r\n0.0\r\n0\r\nENDSEC\r\n0\r\nSECTION\r\n2\r\nCLASSES\r\n0\r\nCLASS\r\n1\r\nACDBDICTIONARYWDFLT\r\n2\r\nAcDbDictionaryWithDefault\r\n3\r\nObjectDBX Classes\r\n90\r\n32768\r\n91\r\n1\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nMATERIAL\r\n2\r\nAcDbMaterial\r\n3\r\nObjectDBX Classes\r\n90\r\n0\r\n91\r\n3\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nTABLESTYLE\r\n2\r\nAcDbTableStyle\r\n3\r\nObjectDBX Classes\r\n90\r\n2047\r\n91\r\n1\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nMLEADERSTYLE\r\n2\r\nAcDbMLeaderStyle\r\n3\r\nACDB_MLEADERSTYLE_CLASS\r\n90\r\n4095\r\n91\r\n1\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nSCALE\r\n2\r\nAcDbScale\r\n3\r\nObjectDBX Classes\r\n90\r\n1153\r\n91\r\n17\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nVISUALSTYLE\r\n2\r\nAcDbVisualStyle\r\n3\r\nObjectDBX Classes\r\n90\r\n4095\r\n91\r\n24\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nRASTERVARIABLES\r\n2\r\nAcDbRasterVariables\r\n3\r\nISM\r\n90\r\n0\r\n91\r\n1\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nIMAGEDEF\r\n2\r\nAcDbRasterImageDef\r\n3\r\nISM\r\n90\r\n0\r\n91\r\n@@IMAGE_COUNT@@\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nIMAGE\r\n2\r\nAcDbRasterImage\r\n3\r\nISM\r\n90\r\n2175\r\n91\r\n@@IMAGE_COUNT@@\r\n280\r\n0\r\n281\r\n1\r\n0\r\nCLASS\r\n1\r\nIMAGEDEF_REACTOR\r\n2\r\nAcDbRasterImageDefReactor\r\n3\r\nL\"\"\r\n90\r\n1\r\n91\r\n@@IMAGE_COUNT@@\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nDICTIONARYVAR\r\n2\r\nAcDbDictionaryVar\r\n3\r\nObjectDBX Classes\r\n90\r\n0\r\n91\r\n3\r\n280\r\n0\r\n281\r\n0\r\n0\r\nCLASS\r\n1\r\nCELLSTYLEMAP\r\n2\r\nAcDbCellStyleMap\r\n3\r\nObjectDBX Classes\r\n90\r\n1152\r\n91\r\n1\r\n280\r\n0\r\n281\r\n0\r\n0\r\nENDSEC\r\n0\r\nSECTION\r\n2\r\nTABLES\r\n0\r\nTABLE\r\n2\r\nVPORT\r\n5\r\n6\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n1\r\n0\r\nVPORT\r\n5\r\n7\r\n330\r\n6\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbViewportTableRecord\r\n2\r\n*Active\r\n70\r\n0\r\n10\r\n0.0\r\n20\r\n0.0\r\n11\r\n1.0\r\n21\r\n1.0\r\n12\r\n@@CX@@\r\n22\r\n@@CY@@\r\n13\r\n0.0\r\n23\r\n0.0\r\n14\r\n10.0\r\n24\r\n10.0\r\n15\r\n10.0\r\n25\r\n10.0\r\n16\r\n0.0\r\n26\r\n0.0\r\n36\r\n1.0\r\n17\r\n0.0\r\n27\r\n0.0\r\n37\r\n0.0\r\n40\r\n@@VIEW_HEIGHT@@\r\n41\r\n2.490170380078637\r\n42\r\n50.0\r\n43\r\n0.0\r\n44\r\n0.0\r\n50\r\n0.0\r\n51\r\n0.0\r\n71\r\n16\r\n72\r\n1000\r\n73\r\n1\r\n74\r\n3\r\n75\r\n0\r\n76\r\n0\r\n77\r\n0\r\n78\r\n0\r\n281\r\n0\r\n65\r\n1\r\n110\r\n0.0\r\n120\r\n0.0\r\n130\r\n0.0\r\n111\r\n1.0\r\n121\r\n0.0\r\n131\r\n0.0\r\n112\r\n0.0\r\n122\r\n1.0\r\n132\r\n0.0\r\n79\r\n0\r\n146\r\n0.0\r\n60\r\n3\r\n61\r\n5\r\n292\r\n1\r\n282\r\n1\r\n141\r\n0.0\r\n142\r\n0.0\r\n63\r\n250\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nLTYPE\r\n5\r\n2\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n1\r\n0\r\nLTYPE\r\n5\r\n10\r\n330\r\n2\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLinetypeTableRecord\r\n2\r\nByBlock\r\n70\r\n0\r\n3\r\n\r\n72\r\n0\r\n73\r\n0\r\n40\r\n0.0\r\n0\r\nLTYPE\r\n5\r\n11\r\n330\r\n2\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLinetypeTableRecord\r\n2\r\nByLayer\r\n70\r\n0\r\n3\r\n\r\n72\r\n0\r\n73\r\n0\r\n40\r\n0.0\r\n0\r\nLTYPE\r\n5\r\n12\r\n330\r\n2\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLinetypeTableRecord\r\n2\r\nContinuous\r\n70\r\n0\r\n3\r\nSolid line\r\n72\r\n65\r\n73\r\n0\r\n40\r\n0.0\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nLAYER\r\n5\r\n3\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n7\r\n0\r\nLAYER\r\n5\r\n13\r\n330\r\n3\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLayerTableRecord\r\n2\r\n0\r\n70\r\n0\r\n62\r\n7\r\n6\r\nContinuous\r\n370\r\n-3\r\n390\r\n17\r\n347\r\n1F\r\n348\r\n0\r\n0\r\nLAYER\r\n5\r\n800\r\n330\r\n3\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLayerTableRecord\r\n2\r\nTOPO_TITLE\r\n70\r\n0\r\n62\r\n7\r\n6\r\nContinuous\r\n370\r\n-3\r\n390\r\n17\r\n347\r\n1F\r\n348\r\n0\r\n0\r\nLAYER\r\n5\r\n801\r\n330\r\n3\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLayerTableRecord\r\n2\r\nTOPO_TEXT\r\n70\r\n0\r\n62\r\n7\r\n6\r\nContinuous\r\n370\r\n-3\r\n390\r\n17\r\n347\r\n1F\r\n348\r\n0\r\n0\r\nLAYER\r\n5\r\n802\r\n330\r\n3\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLayerTableRecord\r\n2\r\nTOPO_IP\r\n70\r\n0\r\n62\r\n4\r\n6\r\nContinuous\r\n370\r\n-3\r\n390\r\n17\r\n347\r\n1F\r\n348\r\n0\r\n0\r\nLAYER\r\n5\r\n803\r\n330\r\n3\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLayerTableRecord\r\n2\r\nTOPO_FRAME\r\n70\r\n0\r\n62\r\n8\r\n6\r\nContinuous\r\n370\r\n-3\r\n390\r\n17\r\n347\r\n1F\r\n348\r\n0\r\n0\r\nLAYER\r\n5\r\n804\r\n330\r\n3\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLayerTableRecord\r\n2\r\nTOPO_LINK\r\n70\r\n0\r\n62\r\n5\r\n6\r\nContinuous\r\n370\r\n-3\r\n390\r\n17\r\n347\r\n1F\r\n348\r\n0\r\n0\r\nLAYER\r\n5\r\n805\r\n330\r\n3\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbLayerTableRecord\r\n2\r\nTOPO_PHOTO\r\n70\r\n0\r\n62\r\n7\r\n6\r\nContinuous\r\n370\r\n-3\r\n390\r\n17\r\n347\r\n1F\r\n348\r\n0\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nSTYLE\r\n5\r\nA\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n2\r\n0\r\nSTYLE\r\n5\r\nB\r\n330\r\nA\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbTextStyleTableRecord\r\n2\r\nStandard\r\n70\r\n0\r\n40\r\n0.0\r\n41\r\n1.0\r\n50\r\n0.0\r\n71\r\n0\r\n42\r\n2.5\r\n3\r\nmsyh.ttc\r\n4\r\n\r\n0\r\nSTYLE\r\n5\r\nC\r\n330\r\nA\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbTextStyleTableRecord\r\n2\r\nAnnotative\r\n70\r\n0\r\n40\r\n0.0\r\n41\r\n1.0\r\n50\r\n0.0\r\n71\r\n0\r\n42\r\n0.2\r\n3\r\ntxt.shx\r\n4\r\n\r\n1001\r\nAcadAnnotative\r\n1000\r\nAnnotativeData\r\n1002\r\n{\r\n1070\r\n1\r\n1070\r\n1\r\n1002\r\n}\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nVIEW\r\n5\r\n4\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n0\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nUCS\r\n5\r\n5\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n0\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nAPPID\r\n5\r\n8\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n2\r\n0\r\nAPPID\r\n5\r\n9\r\n330\r\n8\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbRegAppTableRecord\r\n2\r\nACAD\r\n70\r\n0\r\n0\r\nAPPID\r\n5\r\nD\r\n330\r\n8\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbRegAppTableRecord\r\n2\r\nAcadAnnotative\r\n70\r\n0\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nDIMSTYLE\r\n5\r\nE\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n2\r\n100\r\nAcDbDimStyleTable\r\n71\r\n0\r\n0\r\nDIMSTYLE\r\n105\r\n43\r\n330\r\nE\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbDimStyleTableRecord\r\n2\r\nISO-25\r\n70\r\n0\r\n41\r\n2.5\r\n42\r\n0.625\r\n43\r\n3.75\r\n44\r\n1.25\r\n73\r\n0\r\n74\r\n0\r\n77\r\n1\r\n78\r\n8\r\n140\r\n2.5\r\n141\r\n2.5\r\n143\r\n0.03937007874016\r\n147\r\n0.625\r\n171\r\n3\r\n172\r\n1\r\n271\r\n2\r\n272\r\n2\r\n274\r\n3\r\n283\r\n0\r\n284\r\n8\r\n340\r\nB\r\n0\r\nDIMSTYLE\r\n105\r\n5D\r\n330\r\nE\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbDimStyleTableRecord\r\n2\r\nAnnotative\r\n70\r\n0\r\n41\r\n2.5\r\n42\r\n0.625\r\n43\r\n3.75\r\n44\r\n1.25\r\n73\r\n0\r\n74\r\n0\r\n77\r\n1\r\n78\r\n8\r\n140\r\n2.5\r\n141\r\n2.5\r\n143\r\n0.03937007874016\r\n147\r\n0.625\r\n171\r\n3\r\n172\r\n1\r\n271\r\n2\r\n272\r\n2\r\n274\r\n3\r\n283\r\n0\r\n284\r\n8\r\n340\r\nB\r\n1001\r\nAcadAnnotative\r\n1000\r\nAnnotativeData\r\n1002\r\n{\r\n1070\r\n1\r\n1070\r\n1\r\n1002\r\n}\r\n0\r\nENDTAB\r\n0\r\nTABLE\r\n2\r\nBLOCK_RECORD\r\n5\r\n1\r\n330\r\n0\r\n100\r\nAcDbSymbolTable\r\n70\r\n1\r\n0\r\nBLOCK_RECORD\r\n5\r\n29\r\n330\r\n1\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbBlockTableRecord\r\n2\r\n*Model_Space\r\n340\r\n2C\r\n70\r\n0\r\n280\r\n1\r\n281\r\n0\r\n0\r\nBLOCK_RECORD\r\n5\r\n25\r\n330\r\n1\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbBlockTableRecord\r\n2\r\n*Paper_Space\r\n340\r\n28\r\n70\r\n0\r\n280\r\n1\r\n281\r\n0\r\n0\r\nBLOCK_RECORD\r\n5\r\n2D\r\n330\r\n1\r\n100\r\nAcDbSymbolTableRecord\r\n100\r\nAcDbBlockTableRecord\r\n2\r\n*Paper_Space0\r\n340\r\n30\r\n70\r\n0\r\n280\r\n1\r\n281\r\n0\r\n0\r\nENDTAB\r\n0\r\nENDSEC\r\n0\r\nSECTION\r\n2\r\nBLOCKS\r\n0\r\nBLOCK\r\n5\r\n2A\r\n330\r\n29\r\n100\r\nAcDbEntity\r\n8\r\n0\r\n100\r\nAcDbBlockBegin\r\n2\r\n*Model_Space\r\n70\r\n0\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n3\r\n*Model_Space\r\n1\r\n\r\n0\r\nENDBLK\r\n5\r\n2B\r\n330\r\n29\r\n100\r\nAcDbEntity\r\n8\r\n0\r\n100\r\nAcDbBlockEnd\r\n0\r\nBLOCK\r\n5\r\n26\r\n330\r\n25\r\n100\r\nAcDbEntity\r\n67\r\n1\r\n8\r\n0\r\n100\r\nAcDbBlockBegin\r\n2\r\n*Paper_Space\r\n70\r\n0\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n3\r\n*Paper_Space\r\n1\r\n\r\n0\r\nENDBLK\r\n5\r\n27\r\n330\r\n25\r\n100\r\nAcDbEntity\r\n67\r\n1\r\n8\r\n0\r\n100\r\nAcDbBlockEnd\r\n0\r\nBLOCK\r\n5\r\n2E\r\n330\r\n2D\r\n100\r\nAcDbEntity\r\n8\r\n0\r\n100\r\nAcDbBlockBegin\r\n2\r\n*Paper_Space0\r\n70\r\n0\r\n10\r\n0.0\r\n20\r\n0.0\r\n30\r\n0.0\r\n3\r\n*Paper_Space0\r\n1\r\n\r\n0\r\nENDBLK\r\n5\r\n2F\r\n330\r\n2D\r\n100\r\nAcDbEntity\r\n8\r\n0\r\n100\r\nAcDbBlockEnd\r\n0\r\nENDSEC\r\n0\r\nSECTION\r\n2\r\nENTITIES\r\n@@ENTITIES@@0\r\nENDSEC\r\n0\r\nSECTION\r\n2\r\nOBJECTS\r\n0\r\nDICTIONARY\r\n5\r\n14\r\n330\r\n0\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nACAD_COLOR\r\n350\r\n20\r\n3\r\nACAD_DATALINK\r\n350\r\n5E\r\n3\r\nACAD_GROUP\r\n350\r\n15\r\n3\r\nACAD_IMAGE_DICT\r\n350\r\n5F\r\n3\r\nACAD_IMAGE_VARS\r\n350\r\n60\r\n3\r\nACAD_LAYOUT\r\n350\r\n1B\r\n3\r\nACAD_MATERIAL\r\n350\r\n1C\r\n3\r\nACAD_MLEADERSTYLE\r\n350\r\n23\r\n3\r\nACAD_MLINESTYLE\r\n350\r\n18\r\n3\r\nACAD_PLOTSETTINGS\r\n350\r\n1A\r\n3\r\nACAD_PLOTSTYLENAME\r\n350\r\n16\r\n3\r\nACAD_SCALELIST\r\n350\r\n31\r\n3\r\nACAD_TABLESTYLE\r\n350\r\n21\r\n3\r\nACAD_VISUALSTYLE\r\n350\r\n44\r\n3\r\nACDB_RECOMPOSE_DATA\r\n350\r\n6A\r\n3\r\nAcDbVariableDictionary\r\n350\r\n64\r\n0\r\nDICTIONARY\r\n5\r\n20\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n0\r\nDICTIONARY\r\n5\r\n5E\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n280\r\n1\r\n281\r\n1\r\n0\r\nDICTIONARY\r\n5\r\n15\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n0\r\nDICTIONARY\r\n5\r\n5F\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n@@IMAGE_ENTRIES@@0\r\nRASTERVARIABLES\r\n5\r\n60\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbRasterVariables\r\n90\r\n0\r\n70\r\n1\r\n71\r\n1\r\n72\r\n1\r\n0\r\nDICTIONARY\r\n5\r\n1B\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nModel\r\n350\r\n2C\r\n3\r\n布局1\r\n350\r\n28\r\n3\r\n布局2\r\n350\r\n30\r\n0\r\nDICTIONARY\r\n5\r\n1C\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nByBlock\r\n350\r\n1E\r\n3\r\nByLayer\r\n350\r\n1D\r\n3\r\nGlobal\r\n350\r\n1F\r\n0\r\nDICTIONARY\r\n5\r\n23\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nStandard\r\n350\r\n24\r\n0\r\nDICTIONARY\r\n5\r\n18\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nStandard\r\n350\r\n19\r\n0\r\nDICTIONARY\r\n5\r\n1A\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n0\r\nACDBDICTIONARYWDFLT\r\n5\r\n16\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nNormal\r\n350\r\n17\r\n100\r\nAcDbDictionaryWithDefault\r\n340\r\n17\r\n0\r\nDICTIONARY\r\n5\r\n31\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nA0\r\n350\r\n32\r\n3\r\nA1\r\n350\r\n33\r\n3\r\nA2\r\n350\r\n34\r\n3\r\nA3\r\n350\r\n35\r\n3\r\nA4\r\n350\r\n36\r\n3\r\nA5\r\n350\r\n37\r\n3\r\nA6\r\n350\r\n38\r\n3\r\nA7\r\n350\r\n39\r\n3\r\nA8\r\n350\r\n3A\r\n3\r\nA9\r\n350\r\n3B\r\n3\r\nB0\r\n350\r\n3C\r\n3\r\nB1\r\n350\r\n3D\r\n3\r\nB2\r\n350\r\n3E\r\n3\r\nB3\r\n350\r\n3F\r\n3\r\nB4\r\n350\r\n40\r\n3\r\nB5\r\n350\r\n41\r\n3\r\nB6\r\n350\r\n42\r\n0\r\nDICTIONARY\r\n5\r\n21\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nStandard\r\n350\r\n22\r\n0\r\nDICTIONARY\r\n5\r\n44\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\n2dWireframe\r\n350\r\n4A\r\n3\r\nBasic\r\n350\r\n49\r\n3\r\nBrighten\r\n350\r\n50\r\n3\r\nColorChange\r\n350\r\n54\r\n3\r\nConceptual\r\n350\r\n4D\r\n3\r\nDim\r\n350\r\n4F\r\n3\r\nEdgeColorOff\r\n350\r\n5C\r\n3\r\nFacepattern\r\n350\r\n53\r\n3\r\nFlat\r\n350\r\n45\r\n3\r\nFlatWithEdges\r\n350\r\n46\r\n3\r\nGouraud\r\n350\r\n47\r\n3\r\nGouraudWithEdges\r\n350\r\n48\r\n3\r\nHidden\r\n350\r\n4C\r\n3\r\nJitterOff\r\n350\r\n5A\r\n3\r\nLinepattern\r\n350\r\n52\r\n3\r\nOverhangOff\r\n350\r\n5B\r\n3\r\nRealistic\r\n350\r\n4E\r\n3\r\nShaded\r\n350\r\n59\r\n3\r\nShaded with edges\r\n350\r\n58\r\n3\r\nShades of Gray\r\n350\r\n55\r\n3\r\nSketchy\r\n350\r\n56\r\n3\r\nThicken\r\n350\r\n51\r\n3\r\nWireframe\r\n350\r\n4B\r\n3\r\nX-Ray\r\n350\r\n57\r\n0\r\nXRECORD\r\n5\r\n6A\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbXrecord\r\n280\r\n1\r\n90\r\n1\r\n330\r\n22\r\n0\r\nDICTIONARY\r\n5\r\n64\r\n102\r\n{ACAD_REACTORS\r\n330\r\n14\r\n102\r\n}\r\n330\r\n14\r\n100\r\nAcDbDictionary\r\n281\r\n1\r\n3\r\nCANNOSCALE\r\n350\r\n67\r\n3\r\nCMLEADERSTYLE\r\n350\r\n66\r\n3\r\nCTABLESTYLE\r\n350\r\n65\r\n@@IMAGE_OBJECTS@@0\r\nLAYOUT\r\n5\r\n2C\r\n102\r\n{ACAD_REACTORS\r\n330\r\n1B\r\n102\r\n}\r\n330\r\n1B\r\n100\r\nAcDbPlotSettings\r\n1\r\n\r\n2\r\nnone_device\r\n4\r\n\r\n6\r\n\r\n40\r\n0.0\r\n41\r\n0.0\r\n42\r\n0.0\r\n43\r\n0.0\r\n44\r\n0.0\r\n45\r\n0.0\r\n46\r\n0.0\r\n47\r\n0.0\r\n48\r\n0.0\r\n49\r\n0.0\r\n140\r\n0.0\r\n141\r\n0.0\r\n142\r\n1.0\r\n143\r\n1.0\r\n70\r\n1712\r\n72\r\n0\r\n73\r\n0\r\n74\r\n0\r\n7\r\n\r\n75\r\n0\r\n76\r\n0\r\n77\r\n2\r\n78\r\n300\r\n147\r\n1.0\r\n148\r\n0.0\r\n149\r\n0.0\r\n100\r\nAcDbLayout\r\n1\r\nModel\r\n70\r\n1\r\n71\r\n0\r\n10\r\n0.0\r\n20\r\n0.0\r\n11\r\n12.0\r\n21\r\n9.0\r\n12\r\n0.0\r\n22\r\n0.0\r\n32\r\n0.0\r\n14\r\n0.0\r\n24\r\n0.0\r\n34\r\n0.0\r\n15\r\n0.0\r\n25\r\n0.0\r\n35\r\n0.0\r\n146\r\n0.0\r\n13\r\n0.0\r\n23\r\n0.0\r\n33\r\n0.0\r\n16\r\n1.0\r\n26\r\n0.0\r\n36\r\n0.0\r\n17\r\n0.0\r\n27\r\n1.0\r\n37\r\n0.0\r\n76\r\n0\r\n330\r\n29\r\n331\r\n7\r\n0\r\nLAYOUT\r\n5\r\n28\r\n102\r\n{ACAD_REACTORS\r\n330\r\n1B\r\n102\r\n}\r\n330\r\n1B\r\n100\r\nAcDbPlotSettings\r\n1\r\n\r\n2\r\nnone_device\r\n4\r\n\r\n6\r\n\r\n40\r\n0.0\r\n41\r\n0.0\r\n42\r\n0.0\r\n43\r\n0.0\r\n44\r\n0.0\r\n45\r\n0.0\r\n46\r\n0.0\r\n47\r\n0.0\r\n48\r\n0.0\r\n49\r\n0.0\r\n140\r\n0.0\r\n141\r\n0.0\r\n142\r\n1.0\r\n143\r\n1.0\r\n70\r\n688\r\n72\r\n0\r\n73\r\n0\r\n74\r\n5\r\n7\r\n\r\n75\r\n16\r\n76\r\n0\r\n77\r\n2\r\n78\r\n300\r\n147\r\n1.0\r\n148\r\n0.0\r\n149\r\n0.0\r\n100\r\nAcDbLayout\r\n1\r\n布局1\r\n70\r\n1\r\n71\r\n1\r\n10\r\n0.0\r\n20\r\n0.0\r\n11\r\n12.0\r\n21\r\n9.0\r\n12\r\n0.0\r\n22\r\n0.0\r\n32\r\n0.0\r\n14\r\n0.0\r\n24\r\n0.0\r\n34\r\n0.0\r\n15\r\n0.0\r\n25\r\n0.0\r\n35\r\n0.0\r\n146\r\n0.0\r\n13\r\n0.0\r\n23\r\n0.0\r\n33\r\n0.0\r\n16\r\n1.0\r\n26\r\n0.0\r\n36\r\n0.0\r\n17\r\n0.0\r\n27\r\n1.0\r\n37\r\n0.0\r\n76\r\n0\r\n330\r\n25\r\n0\r\nLAYOUT\r\n5\r\n30\r\n102\r\n{ACAD_REACTORS\r\n330\r\n1B\r\n102\r\n}\r\n330\r\n1B\r\n100\r\nAcDbPlotSettings\r\n1\r\n\r\n2\r\nnone_device\r\n4\r\n\r\n6\r\n\r\n40\r\n0.0\r\n41\r\n0.0\r\n42\r\n0.0\r\n43\r\n0.0\r\n44\r\n0.0\r\n45\r\n0.0\r\n46\r\n0.0\r\n47\r\n0.0\r\n48\r\n0.0\r\n49\r\n0.0\r\n140\r\n0.0\r\n141\r\n0.0\r\n142\r\n1.0\r\n143\r\n1.0\r\n70\r\n688\r\n72\r\n0\r\n73\r\n0\r\n74\r\n5\r\n7\r\n\r\n75\r\n16\r\n76\r\n0\r\n77\r\n2\r\n78\r\n300\r\n147\r\n1.0\r\n148\r\n0.0\r\n149\r\n0.0\r\n100\r\nAcDbLayout\r\n1\r\n布局2\r\n70\r\n1\r\n71\r\n2\r\n10\r\n0.0\r\n20\r\n0.0\r\n11\r\n12.0\r\n21\r\n9.0\r\n12\r\n0.0\r\n22\r\n0.0\r\n32\r\n0.0\r\n14\r\n0.0\r\n24\r\n0.0\r\n34\r\n0.0\r\n15\r\n0.0\r\n25\r\n0.0\r\n35\r\n0.0\r\n146\r\n0.0\r\n13\r\n0.0\r\n23\r\n0.0\r\n33\r\n0.0\r\n16\r\n1.0\r\n26\r\n0.0\r\n36\r\n0.0\r\n17\r\n0.0\r\n27\r\n1.0\r\n37\r\n0.0\r\n76\r\n0\r\n330\r\n2D\r\n0\r\nMATERIAL\r\n5\r\n1E\r\n102\r\n{ACAD_REACTORS\r\n330\r\n1C\r\n102\r\n}\r\n330\r\n1C\r\n100\r\nAcDbMaterial\r\n1\r\nByBlock\r\n72\r\n0\r\n73\r\n2\r\n77\r\n0\r\n78\r\n2\r\n171\r\n0\r\n172\r\n2\r\n175\r\n0\r\n176\r\n2\r\n179\r\n0\r\n270\r\n2\r\n274\r\n2\r\n94\r\n127\r\n0\r\nMATERIAL\r\n5\r\n1D\r\n102\r\n{ACAD_REACTORS\r\n330\r\n1C\r\n102\r\n}\r\n330\r\n1C\r\n100\r\nAcDbMaterial\r\n1\r\nByLayer\r\n72\r\n0\r\n73\r\n2\r\n77\r\n0\r\n78\r\n2\r\n171\r\n0\r\n172\r\n2\r\n175\r\n0\r\n176\r\n2\r\n179\r\n0\r\n270\r\n2\r\n274\r\n2\r\n94\r\n127\r\n0\r\nMATERIAL\r\n5\r\n1F\r\n102\r\n{ACAD_REACTORS\r\n330\r\n1C\r\n102\r\n}\r\n330\r\n1C\r\n100\r\nAcDbMaterial\r\n1\r\nGlobal\r\n72\r\n0\r\n73\r\n2\r\n77\r\n0\r\n78\r\n2\r\n171\r\n0\r\n172\r\n2\r\n175\r\n0\r\n176\r\n2\r\n179\r\n0\r\n270\r\n2\r\n274\r\n2\r\n94\r\n127\r\n0\r\nMLEADERSTYLE\r\n5\r\n24\r\n102\r\n{ACAD_REACTORS\r\n330\r\n23\r\n102\r\n}\r\n330\r\n23\r\n100\r\nAcDbMLeaderStyle\r\n179\r\n2\r\n170\r\n2\r\n171\r\n1\r\n172\r\n0\r\n90\r\n2\r\n40\r\n0.0\r\n41\r\n0.0\r\n173\r\n1\r\n91\r\n-1056964608\r\n340\r\n10\r\n92\r\n-2\r\n290\r\n1\r\n42\r\n2.0\r\n291\r\n1\r\n43\r\n8.0\r\n3\r\nStandard\r\n44\r\n4.0\r\n300\r\n\r\n342\r\nB\r\n174\r\n1\r\n178\r\n1\r\n175\r\n1\r\n176\r\n0\r\n93\r\n-1056964608\r\n45\r\n4.0\r\n292\r\n0\r\n297\r\n0\r\n46\r\n5.0\r\n94\r\n-1056964608\r\n47\r\n1.0\r\n49\r\n1.0\r\n140\r\n1.0\r\n293\r\n1\r\n141\r\n0.0\r\n294\r\n1\r\n177\r\n0\r\n142\r\n1.0\r\n295\r\n1\r\n296\r\n0\r\n143\r\n3.75\r\n271\r\n0\r\n272\r\n9\r\n273\r\n9\r\n298\r\n0\r\n0\r\nMLINESTYLE\r\n5\r\n19\r\n102\r\n{ACAD_REACTORS\r\n330\r\n18\r\n102\r\n}\r\n330\r\n18\r\n100\r\nAcDbMlineStyle\r\n2\r\nSTANDARD\r\n70\r\n0\r\n3\r\n\r\n62\r\n256\r\n51\r\n90.0\r\n52\r\n90.0\r\n71\r\n2\r\n49\r\n0.5\r\n62\r\n256\r\n6\r\nBYLAYER\r\n49\r\n-0.5\r\n62\r\n256\r\n6\r\nBYLAYER\r\n0\r\nACDBPLACEHOLDER\r\n5\r\n17\r\n102\r\n{ACAD_REACTORS\r\n330\r\n16\r\n102\r\n}\r\n330\r\n16\r\n0\r\nSCALE\r\n5\r\n32\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:1\r\n140\r\n1.0\r\n141\r\n1.0\r\n290\r\n1\r\n0\r\nSCALE\r\n5\r\n33\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:2\r\n140\r\n1.0\r\n141\r\n2.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n34\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:4\r\n140\r\n1.0\r\n141\r\n4.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n35\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:5\r\n140\r\n1.0\r\n141\r\n5.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n36\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:8\r\n140\r\n1.0\r\n141\r\n8.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n37\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:10\r\n140\r\n1.0\r\n141\r\n10.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n38\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:16\r\n140\r\n1.0\r\n141\r\n16.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n39\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:20\r\n140\r\n1.0\r\n141\r\n20.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n3A\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:30\r\n140\r\n1.0\r\n141\r\n30.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n3B\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:40\r\n140\r\n1.0\r\n141\r\n40.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n3C\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:50\r\n140\r\n1.0\r\n141\r\n50.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n3D\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n1:100\r\n140\r\n1.0\r\n141\r\n100.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n3E\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n2:1\r\n140\r\n2.0\r\n141\r\n1.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n3F\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n4:1\r\n140\r\n4.0\r\n141\r\n1.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n40\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n8:1\r\n140\r\n8.0\r\n141\r\n1.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n41\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n10:1\r\n140\r\n10.0\r\n141\r\n1.0\r\n290\r\n0\r\n0\r\nSCALE\r\n5\r\n42\r\n102\r\n{ACAD_REACTORS\r\n330\r\n31\r\n102\r\n}\r\n330\r\n31\r\n100\r\nAcDbScale\r\n70\r\n0\r\n300\r\n100:1\r\n140\r\n100.0\r\n141\r\n1.0\r\n290\r\n0\r\n0\r\nTABLESTYLE\r\n5\r\n22\r\n102\r\n{ACAD_XDICTIONARY\r\n360\r\n68\r\n102\r\n}\r\n102\r\n{ACAD_REACTORS\r\n330\r\n21\r\n102\r\n}\r\n330\r\n21\r\n100\r\nAcDbTableStyle\r\n280\r\n0\r\n3\r\nStandard\r\n70\r\n0\r\n71\r\n0\r\n40\r\n1.5\r\n41\r\n1.5\r\n280\r\n0\r\n281\r\n0\r\n7\r\nStandard\r\n140\r\n4.5\r\n170\r\n2\r\n62\r\n256\r\n63\r\n7\r\n283\r\n0\r\n90\r\n512\r\n91\r\n0\r\n1\r\n\r\n274\r\n-2\r\n284\r\n1\r\n64\r\n0\r\n275\r\n-2\r\n285\r\n1\r\n65\r\n0\r\n276\r\n-2\r\n286\r\n1\r\n66\r\n0\r\n277\r\n-2\r\n287\r\n1\r\n67\r\n0\r\n278\r\n-2\r\n288\r\n1\r\n68\r\n0\r\n279\r\n-2\r\n289\r\n1\r\n69\r\n0\r\n7\r\nStandard\r\n140\r\n6.0\r\n170\r\n5\r\n62\r\n256\r\n63\r\n7\r\n283\r\n0\r\n90\r\n512\r\n91\r\n0\r\n1\r\n\r\n274\r\n-2\r\n284\r\n1\r\n64\r\n0\r\n275\r\n-2\r\n285\r\n1\r\n65\r\n0\r\n276\r\n-2\r\n286\r\n1\r\n66\r\n0\r\n277\r\n-2\r\n287\r\n1\r\n67\r\n0\r\n278\r\n-2\r\n288\r\n1\r\n68\r\n0\r\n279\r\n-2\r\n289\r\n1\r\n69\r\n0\r\n7\r\nStandard\r\n140\r\n4.5\r\n170\r\n5\r\n62\r\n256\r\n63\r\n7\r\n283\r\n0\r\n90\r\n512\r\n91\r\n0\r\n1\r\n\r\n274\r\n-2\r\n284\r\n1\r\n64\r\n0\r\n275\r\n-2\r\n285\r\n1\r\n65\r\n0\r\n276\r\n-2\r\n286\r\n1\r\n66\r\n0\r\n277\r\n-2\r\n287\r\n1\r\n67\r\n0\r\n278\r\n-2\r\n288\r\n1\r\n68\r\n0\r\n279\r\n-2\r\n289\r\n1\r\n69\r\n0\r\n0\r\nVISUALSTYLE\r\n5\r\n4A\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\n2dWireframe\r\n70\r\n4\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n0\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n49\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nBasic\r\n70\r\n7\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n1\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n50\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nBrighten\r\n70\r\n12\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n50.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n54\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nColorChange\r\n70\r\n16\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n8\r\n420\r\n8421504\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n8\r\n420\r\n8421504\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n4D\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nConceptual\r\n70\r\n9\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n3\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n179.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n4F\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nDim\r\n70\r\n11\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n-50.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n5C\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nEdgeColorOff\r\n70\r\n22\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n40\r\n0.6\r\n176\r\n0\r\n40\r\n30.0\r\n176\r\n0\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n4\r\n176\r\n0\r\n62\r\n7\r\n176\r\n0\r\n62\r\n257\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n8\r\n176\r\n2\r\n62\r\n7\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n6\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n62\r\n7\r\n176\r\n0\r\n90\r\n5\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n40\r\n0.0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n1\r\n176\r\n0\r\n290\r\n1\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n40\r\n0.0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n62\r\n18\r\n420\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n3\r\n176\r\n0\r\n62\r\n5\r\n420\r\n255\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n1\r\nstrokes_ogs.tif\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n0\r\nVISUALSTYLE\r\n5\r\n53\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nFacepattern\r\n70\r\n15\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n45\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nFlat\r\n70\r\n0\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n13\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n46\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nFlatWithEdges\r\n70\r\n1\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n13\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n47\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nGouraud\r\n70\r\n2\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n13\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n48\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nGouraudWithEdges\r\n70\r\n3\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n13\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n4C\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nHidden\r\n70\r\n6\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n40.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n5A\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nJitterOff\r\n70\r\n20\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n40\r\n0.6\r\n176\r\n0\r\n40\r\n30.0\r\n176\r\n0\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n4\r\n176\r\n0\r\n62\r\n7\r\n176\r\n0\r\n62\r\n257\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n10\r\n176\r\n2\r\n62\r\n7\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n6\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n62\r\n7\r\n176\r\n0\r\n90\r\n5\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n40\r\n0.0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n1\r\n176\r\n0\r\n290\r\n1\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n40\r\n0.0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n62\r\n18\r\n420\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n3\r\n176\r\n0\r\n62\r\n5\r\n420\r\n255\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n1\r\nstrokes_ogs.tif\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n0\r\nVISUALSTYLE\r\n5\r\n52\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nLinepattern\r\n70\r\n14\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n7\r\n176\r\n1\r\n90\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n5B\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nOverhangOff\r\n70\r\n21\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n40\r\n0.6\r\n176\r\n0\r\n40\r\n30.0\r\n176\r\n0\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n4\r\n176\r\n0\r\n62\r\n7\r\n176\r\n0\r\n62\r\n257\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n9\r\n176\r\n2\r\n62\r\n7\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n90\r\n6\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n62\r\n7\r\n176\r\n0\r\n90\r\n5\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n1\r\n176\r\n0\r\n40\r\n0.0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n1\r\n176\r\n0\r\n290\r\n1\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n40\r\n0.0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n0\r\n176\r\n0\r\n62\r\n18\r\n420\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n3\r\n176\r\n0\r\n62\r\n5\r\n420\r\n255\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n90\r\n50\r\n176\r\n0\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n0\r\n1\r\nstrokes_ogs.tif\r\n176\r\n0\r\n290\r\n0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n0\r\nVISUALSTYLE\r\n5\r\n4E\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nRealistic\r\n70\r\n8\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n13\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n59\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nShaded\r\n70\r\n27\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n8\r\n420\r\n7895160\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n58\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nShaded with edges\r\n70\r\n26\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n10\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n55\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nShades of Gray\r\n70\r\n23\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n40.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n56\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nSketchy\r\n70\r\n24\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n1\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n40.0\r\n176\r\n1\r\n90\r\n11\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n51\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nThicken\r\n70\r\n13\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n12\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n5\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n4B\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nWireframe\r\n70\r\n5\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n0\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n40\r\n0.6\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n4\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nVISUALSTYLE\r\n5\r\n57\r\n102\r\n{ACAD_REACTORS\r\n330\r\n44\r\n102\r\n}\r\n330\r\n44\r\n100\r\nAcDbVisualStyle\r\n2\r\nX-Ray\r\n70\r\n25\r\n177\r\n3\r\n291\r\n0\r\n70\r\n58\r\n90\r\n2\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n0.5\r\n176\r\n1\r\n40\r\n30.0\r\n176\r\n1\r\n62\r\n7\r\n420\r\n16777215\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n62\r\n257\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n8\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n1\r\n176\r\n1\r\n90\r\n6\r\n176\r\n1\r\n90\r\n2\r\n176\r\n1\r\n62\r\n7\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n13\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n1\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n40\r\n0.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n90\r\n0\r\n176\r\n1\r\n62\r\n18\r\n420\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n3\r\n176\r\n1\r\n62\r\n5\r\n420\r\n255\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n90\r\n50\r\n176\r\n1\r\n62\r\n256\r\n176\r\n0\r\n40\r\n1.0\r\n176\r\n0\r\n90\r\n2\r\n176\r\n1\r\n1\r\nstrokes_ogs.tif\r\n176\r\n1\r\n290\r\n0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n40\r\n1.0\r\n176\r\n1\r\n0\r\nDICTIONARYVAR\r\n5\r\n67\r\n102\r\n{ACAD_REACTORS\r\n330\r\n64\r\n102\r\n}\r\n330\r\n64\r\n100\r\nDictionaryVariables\r\n280\r\n0\r\n1\r\n1:1\r\n0\r\nDICTIONARYVAR\r\n5\r\n66\r\n102\r\n{ACAD_REACTORS\r\n330\r\n64\r\n102\r\n}\r\n330\r\n64\r\n100\r\nDictionaryVariables\r\n280\r\n0\r\n1\r\nStandard\r\n0\r\nDICTIONARYVAR\r\n5\r\n65\r\n102\r\n{ACAD_REACTORS\r\n330\r\n64\r\n102\r\n}\r\n330\r\n64\r\n100\r\nDictionaryVariables\r\n280\r\n0\r\n1\r\nStandard\r\n0\r\nDICTIONARY\r\n5\r\n68\r\n330\r\n22\r\n100\r\nAcDbDictionary\r\n280\r\n1\r\n281\r\n1\r\n3\r\nACAD_ROUNDTRIP_2008_TABLESTYLE_CELLSTYLEMAP\r\n360\r\n69\r\n0\r\nCELLSTYLEMAP\r\n5\r\n69\r\n102\r\n{ACAD_REACTORS\r\n330\r\n68\r\n102\r\n}\r\n330\r\n68\r\n100\r\nAcDbCellStyleMap\r\n90\r\n3\r\n300\r\nCELLSTYLE\r\n1\r\nTABLEFORMAT_BEGIN\r\n90\r\n5\r\n170\r\n1\r\n91\r\n0\r\n92\r\n32768\r\n62\r\n257\r\n93\r\n1\r\n300\r\nCONTENTFORMAT\r\n1\r\nCONTENTFORMAT_BEGIN\r\n90\r\n0\r\n91\r\n0\r\n92\r\n512\r\n93\r\n0\r\n300\r\n\r\n40\r\n0.0\r\n140\r\n1.0\r\n94\r\n5\r\n62\r\n256\r\n340\r\nB\r\n144\r\n6.0\r\n309\r\nCONTENTFORMAT_END\r\n171\r\n1\r\n301\r\nMARGIN\r\n1\r\nCELLMARGIN_BEGIN\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n0.18\r\n40\r\n0.18\r\n309\r\nCELLMARGIN_END\r\n94\r\n0\r\n309\r\nTABLEFORMAT_END\r\n1\r\nCELLSTYLE_BEGIN\r\n90\r\n1\r\n91\r\n1\r\n300\r\n_TITLE\r\n309\r\nCELLSTYLE_END\r\n300\r\nCELLSTYLE\r\n1\r\nTABLEFORMAT_BEGIN\r\n90\r\n5\r\n170\r\n1\r\n91\r\n0\r\n92\r\n0\r\n62\r\n257\r\n93\r\n1\r\n300\r\nCONTENTFORMAT\r\n1\r\nCONTENTFORMAT_BEGIN\r\n90\r\n0\r\n91\r\n0\r\n92\r\n512\r\n93\r\n0\r\n300\r\n\r\n40\r\n0.0\r\n140\r\n1.0\r\n94\r\n5\r\n62\r\n256\r\n340\r\nB\r\n144\r\n4.5\r\n309\r\nCONTENTFORMAT_END\r\n171\r\n1\r\n301\r\nMARGIN\r\n1\r\nCELLMARGIN_BEGIN\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n0.18\r\n40\r\n0.18\r\n309\r\nCELLMARGIN_END\r\n94\r\n0\r\n309\r\nTABLEFORMAT_END\r\n1\r\nCELLSTYLE_BEGIN\r\n90\r\n2\r\n91\r\n1\r\n300\r\n_HEADER\r\n309\r\nCELLSTYLE_END\r\n300\r\nCELLSTYLE\r\n1\r\nTABLEFORMAT_BEGIN\r\n90\r\n5\r\n170\r\n1\r\n91\r\n0\r\n92\r\n0\r\n62\r\n257\r\n93\r\n1\r\n300\r\nCONTENTFORMAT\r\n1\r\nCONTENTFORMAT_BEGIN\r\n90\r\n0\r\n91\r\n0\r\n92\r\n512\r\n93\r\n0\r\n300\r\n\r\n40\r\n0.0\r\n140\r\n1.0\r\n94\r\n2\r\n62\r\n256\r\n340\r\nB\r\n144\r\n4.5\r\n309\r\nCONTENTFORMAT_END\r\n171\r\n1\r\n301\r\nMARGIN\r\n1\r\nCELLMARGIN_BEGIN\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n1.5\r\n40\r\n0.18\r\n40\r\n0.18\r\n309\r\nCELLMARGIN_END\r\n94\r\n0\r\n309\r\nTABLEFORMAT_END\r\n1\r\nCELLSTYLE_BEGIN\r\n90\r\n3\r\n91\r\n2\r\n300\r\n_DATA\r\n309\r\nCELLSTYLE_END\r\n0\r\nENDSEC\r\n0\r\nSECTION\r\n2\r\nACDSDATA\r\n70\r\n2\r\n71\r\n2\r\n0\r\nACDSSCHEMA\r\n90\r\n0\r\n1\r\nAcDb_Thumbnail_Schema\r\n2\r\nAcDbDs::ID\r\n280\r\n10\r\n91\r\n0\r\n2\r\nThumbnail_Data\r\n280\r\n15\r\n91\r\n0\r\n101\r\nACDSRECORD\r\n95\r\n0\r\n90\r\n2\r\n2\r\nAcDbDs::TreatedAsObjectData\r\n280\r\n1\r\n291\r\n1\r\n101\r\nACDSRECORD\r\n95\r\n0\r\n90\r\n3\r\n2\r\nAcDbDs::Legacy\r\n280\r\n1\r\n291\r\n1\r\n101\r\nACDSRECORD\r\n1\r\nAcDbDs::ID\r\n90\r\n4\r\n2\r\nAcDs:Indexable\r\n280\r\n1\r\n291\r\n1\r\n101\r\nACDSRECORD\r\n1\r\nAcDbDs::ID\r\n90\r\n5\r\n2\r\nAcDbDs::HandleAttribute\r\n280\r\n7\r\n282\r\n1\r\n0\r\nACDSSCHEMA\r\n90\r\n1\r\n1\r\nAcDb3DSolid_ASM_Data\r\n2\r\nAcDbDs::ID\r\n280\r\n10\r\n91\r\n0\r\n2\r\nASM_Data\r\n280\r\n15\r\n91\r\n0\r\n101\r\nACDSRECORD\r\n95\r\n1\r\n90\r\n2\r\n2\r\nAcDbDs::TreatedAsObjectData\r\n280\r\n1\r\n291\r\n1\r\n101\r\nACDSRECORD\r\n95\r\n1\r\n90\r\n3\r\n2\r\nAcDbDs::Legacy\r\n280\r\n1\r\n291\r\n1\r\n101\r\nACDSRECORD\r\n1\r\nAcDbDs::ID\r\n90\r\n4\r\n2\r\nAcDs:Indexable\r\n280\r\n1\r\n291\r\n1\r\n101\r\nACDSRECORD\r\n1\r\nAcDbDs::ID\r\n90\r\n5\r\n2\r\nAcDbDs::HandleAttribute\r\n280\r\n7\r\n282\r\n1\r\n0\r\nACDSSCHEMA\r\n90\r\n2\r\n1\r\nAcDbDs::TreatedAsObjectDataSchema\r\n2\r\nAcDbDs::TreatedAsObjectData\r\n280\r\n1\r\n91\r\n0\r\n0\r\nACDSSCHEMA\r\n90\r\n3\r\n1\r\nAcDbDs::LegacySchema\r\n2\r\nAcDbDs::Legacy\r\n280\r\n1\r\n91\r\n0\r\n0\r\nACDSSCHEMA\r\n90\r\n4\r\n1\r\nAcDbDs::IndexedPropertySchema\r\n2\r\nAcDs:Indexable\r\n280\r\n1\r\n91\r\n0\r\n0\r\nACDSSCHEMA\r\n90\r\n5\r\n1\r\nAcDbDs::HandleAttributeSchema\r\n2\r\nAcDbDs::HandleAttribute\r\n280\r\n7\r\n91\r\n8\r\n0\r\nENDSEC\r\n0\r\nEOF\r\n";
const drawingPhotos=HOST.photoInfo;
function moveIndex(nodes){
 const map=new Map(nodes.map(n=>[n.id,n])),groups=new Map(),areas=new Map();
 for(const n of nodes){if(!groups.has(n.parent))groups.set(n.parent,[]);groups.get(n.parent).push(n)}
 function area(id){if(!map.has(id))return null;if(!areas.has(id)){const n=map.get(id);areas.set(id,n.area?n:n.areaStop?null:area(n.parent))}return areas.get(id)}
 return {map,groups,area};
}
function setMoveArea(n,owner){
 for(const k of ['area','areaEn','areaSr','areaReview','areaPlant','areaRow','areaStop'])delete n[k];
 if(owner?.area){for(const k of ['area','areaEn','areaSr','areaReview','areaPlant','areaRow'])if(owner[k]!==undefined)n[k]=owner[k]}
 else n.areaStop=true;
}
function moveMembers(ix,id,single){
 const ids=new Set(),detached=[];
 function visit(k){ids.add(k);for(const c of ix.groups.get(k)||[]){if(single&&c.code)detached.push(c);else visit(c.id)}}
 visit(id);return {ids,detached};
}
function regionalEdges(ix,name){
 const inside=id=>ix.area(id)?.area===name;
 return [...ix.map.values()].filter(n=>n.code).flatMap(n=>inside(n.id)&&!inside(n.parent)?[{n,entry:true}]:!inside(n.id)&&inside(n.parent)?[{n,entry:false}]:[]);
}
function movePlan(nodes,s){
 const ix=moveIndex(nodes),{map,groups,area}=ix,source=map.get(s.id),target=map.get(s.parent);
 const region=s.region,edits=new Map(),roots=[],moving=new Set(),anchorsToClear=new Set();
 const mutable=id=>{if(!edits.has(id))edits.set(id,{...map.get(id)});return edits.get(id)};
 const rewire=(n,parent)=>{if(n.id===parent||branch(n.id,groups).has(parent))throw Error('loopError');mutable(n.id).parent=parent;roots.push(n.id)};
 const oldAnchor=(n,forbidden,owner)=>{
  const candidates=[n.placementUnder,n.below,n.parent,...nodes.filter(x=>x.code).map(x=>x.id)];
  return candidates.find(id=>map.get(id)?.code&&!forbidden.has(id)&&(area(id)?.area||'')===(owner?.area||''))||null;
 };
 const resetPin=id=>{const n=mutable(id);delete n.below;delete n.placementUnder;anchorsToClear.add(id)};
 if(region){
  for(const n of nodes)if(area(n.id)?.area===region)moving.add(n.id);
  if(!moving.size||moving.has(s.parent)||s.destRegion===region)throw Error('loopError');
  for(const edge of regionalEdges(ix,region)){
   if(!s.edges.includes(edge.n.id))continue;
   const n=edge.n;rewire(n,s.parent);resetPin(n.id);setMoveArea(mutable(n.id),area(n.id));
   if(!s.parent&&s.destRegion){const a=nodes.find(x=>x.code&&area(x.id)?.area===s.destRegion&&!branch(n.id,groups).has(x.id));if(a)mutable(n.id).placementUnder=a.id}
  }
  if(!roots.length)throw Error('pickEdges');
 }else{
  if(!source?.code)throw Error('select');
  const all=branch(source.id,groups),members=moveMembers(ix,source.id,s.single);
  if(all.has(s.parent))throw Error('loopError');
  for(const id of members.ids)moving.add(id);
  const old=area(source.id),dest=s.destOwner|| (s.keep?old:(s.destRegion?nodes.find(n=>n.area===s.destRegion):area(s.parent)));
  rewire(source,s.parent);resetPin(source.id);setMoveArea(mutable(source.id),dest);
  const propagate=id=>{for(const c of groups.get(id)||[]){if(!moving.has(c.id)||(area(c.id)?.area||'')!==(old?.area||''))continue;
   if(c.area||c.areaStop)setMoveArea(mutable(c.id),dest);propagate(c.id)}};
  if(!s.keep)propagate(source.id);
  if(s.single){if(members.detached.length&&s.left===undefined)throw Error('chooseLeft');
   for(const c of members.detached){if(c.id===s.left||all.has(s.left))throw Error('loopError');
    mutable(c.id).parent=s.left||null;setMoveArea(mutable(c.id),area(c.id));resetPin(c.id)}
  }
  if((s.keep||(s.destOwner&&s.parent))&&(area(s.parent)?.area||'')!==(dest?.area||'')){
   mutable(source.id).placementUnder=oldAnchor(source,all,dest);
  }else if(!s.parent&&s.destRegion){
   mutable(source.id).placementUnder=oldAnchor(source,all,dest);
  }
 }
 // A separate stack in the old location must not be pulled along by the moved card.
 for(const n of nodes){
  if(anchorsToClear.has(n.id))continue;
  for(const key of ['below','placementUnder']){
   if(!n[key])continue;
   if(moving.has(n.id)===moving.has(n[key])&&!anchorsToClear.has(n[key]))continue;
   if(!moving.has(n.id)&&!anchorsToClear.has(n[key])&&!moving.has(n[key]))continue;
   if(moving.has(n.id)&&moving.has(n[key]))continue;
   if(key==='below')delete mutable(n.id).below;else delete mutable(n.id).placementUnder;
  }
 }
 let next=nodes.map(n=>edits.get(n.id)||n);
 for(const id of roots){const n=next.find(x=>x.id===id);next=next.filter(x=>x.id!==id);const i=s.before?next.findIndex(x=>x.id===s.before&&x.parent===n.parent):-1;next.splice(i<0?next.length:i,0,n)}
 try{validate(next)}catch{throw Error('loopError')}
 return {next,roots,moving,edits};
}

function wireCross(a,b){
 if((a[0]===a[2])===(b[0]===b[2]))return null;
 const [v,h]=a[0]===a[2]?[a,b]:[b,a];
 return v[0]>Math.min(h[0],h[2])&&v[0]<Math.max(h[0],h[2])&&h[1]>Math.min(v[1],v[3])&&h[1]<Math.max(v[1],v[3])?[v[0],h[1]]:null;
}
function wireCrossings(segments){
 const points=new Map();
 segments.forEach((a,i)=>{for(let j=0;j<i;j++){const p=wireCross(a,segments[j]);if(p)points.set(p.join(','),p)}});
 return [...points.values()];
}
// 一台设备往下的线：从它底边中点出发连在一起的所有线段
function wiresBelow(segments,x,y){
 const on=(s,p)=>p[0]>=Math.min(s[0],s[2])&&p[0]<=Math.max(s[0],s[2])&&p[1]>=Math.min(s[1],s[3])&&p[1]<=Math.max(s[1],s[3]);
 const ends=s=>[[s[0],s[1]],[s[2],s[3]]],found=new Set(segments.filter(s=>ends(s).some(p=>p[0]===x&&p[1]===y)));
 for(const s of found)for(const o of segments)if(!found.has(o)&&(ends(s).some(p=>on(o,p))||ends(o).some(p=>on(s,p))))found.add(o);
 return [...found];
}
// 上联和设备不在相邻位置时的连线：从上联自己往下的线上就近分出来，绕开设备；
// 尽量不和别的线相交，但不为了躲一次相交绕远路（WIRE_CROSS：躲开一次最多多走这么长）
const WIRE_CROSS=800;
function routeAcross(layout,a,b,dx=0){
 const {cards,segments,dots,cardWidth:w}=layout,margin=7;
 const boxes=cards.map(c=>[c.x,c.y-c.height,c.x+w,c.y]);
 const source=[a.x+w/2,a.y-a.height],own=wiresBelow(segments,...source),start=[source[0],source[1]-margin],end=[b.x+w/2+dx,b.y+margin],port=[end[0],b.y];
 const xs=[...new Set([start[0],end[0],...own.flatMap(s=>[s[0],s[2]]),...boxes.flatMap(z=>[z[0]-margin,z[2]+margin]),...layout.zones.flatMap(z=>[z.x-26,z.x+z.w+26]),...(layout.plants||[]).slice(1).map(p=>p.x-39)])].sort((u,v)=>u-v);
 const near=boxes.map(z=>[z[0]-margin-1,z[1]-margin-1,z[2]+margin+1,z[3]+margin+1]);
 const ys=[...new Set([start[1],end[1],...own.flatMap(s=>[s[1],s[3]]),...boxes.flatMap(z=>[z[1]-margin,z[3]+margin])])].sort((u,v)=>u-v);
 const W=xs.length,total=W*ys.length,dist=new Float64Array(total*2).fill(Infinity),from=new Int32Array(total*2).fill(-1),heap=[];
 function push(item){let i=heap.length;heap.push(item);while(i){const p=(i-1)>>1;if(heap[p][0]<=item[0])break;heap[i]=heap[p];i=p}heap[i]=item}
 function pop(){const best=heap[0],last=heap.pop();if(heap.length){let i=0;while(i*2+1<heap.length){let j=i*2+1;if(j+1<heap.length&&heap[j+1][0]<heap[j][0])j++;if(heap[j][0]>=last[0])break;heap[i]=heap[j];i=j}heap[i]=last}return best}
 const id=(x,y)=>ys.indexOf(y)*W+xs.indexOf(x),point=k=>[xs[k%W],ys[Math.floor(k/W)]];
 const goal=id(...end),cache=new Map(),begin=k=>{for(const s of [k*2,k*2+1]){dist[s]=0;push([0,s])}};
 if(!own.length)begin(id(...start));
 const bus=own.filter(s=>s[1]===s[3]); // 有横线就从横线上分出来，看得清是谁的线
 for(const s of bus.length?bus:own){
  const l=Math.min(s[0],s[2]),r=Math.max(s[0],s[2]),d=Math.min(s[1],s[3]),t=Math.max(s[1],s[3]);
  for(const y of ys)if(y>=d&&y<=t)for(const x of xs)if(x>=l&&x<=r&&!boxes.some(z=>x>=z[0]&&x<=z[2]&&y>=z[1]&&y<=z[3]))begin(id(x,y));
 }
 const others=segments.filter(s=>!own.includes(s));
 function cost(i,j,h){
  const key=Math.min(i,j)*total+Math.max(i,j);if(cache.has(key))return cache.get(key);
  const [x,y]=point(i),[u,v]=point(j),l=Math.min(x,u),r=Math.max(x,u),d=Math.min(y,v),t=Math.max(y,v);
  let c=Math.abs(x-u)+Math.abs(y-v);
  if(!h&&layout.plants?.some(p=>x>=p.x&&x<=p.x+p.w))c*=1.5; // 上下走尽量走在两个大框之间
  if(near.some(z=>r>z[0]&&l<z[2]&&t>z[1]&&d<z[3]))c*=1.1; // 有空就离设备远一点
  if(boxes.some(z=>h?y>=z[1]&&y<=z[3]&&r>z[0]&&l<z[2]:x>=z[0]&&x<=z[2]&&t>z[1]&&d<z[3]))c=Infinity;
  else for(const s of others){
   const vertical=s[0]===s[2];
   if(h!==vertical){ // 平行：不能叠在一起，也不能首尾相接
    if(h?s[1]===y&&Math.min(s[0],s[2])<=r&&Math.max(s[0],s[2])>=l:s[0]===x&&Math.min(s[1],s[3])<=t&&Math.max(s[1],s[3])>=d)c+=1e7;
    continue;
   }
   const at=h?s[0]:s[1],across=h?y:x,p=h?Math.min(s[1],s[3]):Math.min(s[0],s[2]),q=h?Math.max(s[1],s[3]):Math.max(s[0],s[2]);
   if(at<(h?l:d)||at>(h?r:t)||across<p||across>q)continue;
   if(across===p||across===q)c+=1e7; // 碰到线头会看成连在一起
   else if(at<(h?r:t))c+=WIRE_CROSS;
  }
  cache.set(key,c);return c;
 }
 let found=-1;
 while(heap.length){const [d,state]=pop();if(d!==dist[state])continue;const i=state>>1;
  if(i===goal){found=state;break}
  for(const j of [i%W?i-1:-1,i%W<W-1?i+1:-1,i-W,i+W]){
   if(j<0||j>=total)continue;const h=Math.floor(i/W)===Math.floor(j/W),dir=h?0:1,k=j*2+dir,nd=d+cost(i,j,h)+(dir===(state&1)?0:20);
   if(nd<dist[k]){dist[k]=nd;from[k]=state;push([nd,k])}
  }
 }
 if(found<0)throw Error(t('routingFail'));
 const points=[port];for(let k=found;k>=0;k=from[k])points.push(point(k>>1));if(!own.length)points.push(source);else{const tee=points.at(-1);if(!dots.some(p=>p[0]===tee[0]&&p[1]===tee[1]))dots.push(tee)}
 points.reverse();
 const turns=[];for(const p of points){const a=turns.at(-2),b=turns.at(-1);if(a&&((a[0]===b[0]&&p[0]===b[0])||(a[1]===b[1]&&p[1]===b[1])))turns.pop();turns.push(p)}
 for(let i=1;i<turns.length;i++)segments.push([...turns[i-1],...turns[i]]);
}
// 一个区域有几台设备的上联在别的区域：都排在这个区域的第一行，各占一列（用户 2026-12-24）。
// 返回 设备 → 这个区域的主设备（本来就在这里的优先，再看谁带的设备多）。上联在主设备自己下面的不算，那样排要往回绕。
function areaEntries(nodes,ix){
 const heads=new Map(),out=new Map();
 for(const n of nodes){
  const area=n.code&&ix.area(n.id)?.area;if(!area||n.parent&&(ix.area(n.parent)?.area||'')===area)continue;
  if(!n.parent&&(n.placementUnder||n.below))continue;
  if(!heads.has(area))heads.set(area,[]);heads.get(area).push(n);
 }
 for(const list of heads.values()){
  if(list.length<2)continue;
  const size=n=>[...branch(n.id,ix.groups)].filter(id=>ix.map.get(id).code).length;
  const moved=n=>Number(!!(n.placementUnder||n.below));
  const main=list.map(n=>[n,size(n)]).sort((a,b)=>moved(a[0])-moved(b[0])||b[1]-a[1])[0][0],own=branch(main.id,ix.groups);
  for(const n of list)if(n!==main&&n.parent&&!own.has(n.parent))out.set(n.id,main.id);
 }
 return out;
}
function arrangeTopology(nodes,photos,language,ix,entries,late,away=new Map()){
 const changed=new Map(away),beside=new Map(),mains=new Set(entries.values());
 for(const [id,main] of entries){
  beside.set(id,main);
  if(ix.map.get(id).parent!==ix.map.get(main).parent)changed.set(id,ix.map.get(main).parent);
 }
 for(const n of nodes){if(beside.has(n.id)||mains.has(n.id)||away.has(n.id)||!Object.hasOwn(n,'placementUnder')&&!n.below)continue;
  const anchor=Object.hasOwn(n,'placementUnder')?n.placementUnder:n.below;
  if(anchor&&!ix.map.has(anchor)||anchor&&(ix.area(anchor)?.area||'')!==(ix.area(n.id)?.area||'')&&!Object.hasOwn(n,'placementUnder'))continue;
  if(anchor!==n.parent)changed.set(n.id,anchor||null);
 }
 const hops=id=>{let c=0,n=ix.map.get(id);const seen=new Set();while(n?.parent&&!seen.has(n.id)){seen.add(n.id);const p=ix.map.get(n.parent);if((ix.area(p?.id)?.area||'')!==(ix.area(n.id)?.area||''))c++;n=p}return c};
 const displayParent=id=>changed.has(id)?changed.get(id):ix.map.get(id)?.parent;
 for(const [id] of changed){const seen=new Set([id]);let k=displayParent(id);while(k&&!seen.has(k)){seen.add(k);k=displayParent(k)}if(k)changed.set(id,null)}
 const visual=nodes.map(n=>changed.has(n.id)||beside.has(n.id)?{...n,parent:displayParent(n.id),area:ix.area(n.id)?.area||'',_layoutOnly:changed.has(n.id),_beside:beside.get(n.id),_from:changed.has(n.id)&&beside.has(n.id)?ix.area(n.parent)?.area||'':undefined,_lower:changed.has(n.id)&&beside.has(n.id)&&hops(n.parent)>=hops(beside.get(n.id))}:n);
 const layout=layoutBase(visual,photos,language),cards=new Map(layout.cards.map(c=>[c.n.id,c]));
 for(const id of new Set([...changed.keys(),...beside.keys()])){const c=cards.get(id),n=ix.map.get(id),p=cards.get(n.parent);if(c){c.n=n;if(p&&changed.has(id)){if(late)late.push([p,c]);else routeAcross(layout,p,c)}}}
 return layout;
}

// 逐台改区域、改上联时留下的临时位置：上联已经在同一个区域，或者指向自己下面的设备，就不再用
function dropOldPins(nodes){
 if(!nodes.some(n=>Object.hasOwn(n,'placementUnder')))return nodes;
 const ix=moveIndex(nodes),name=id=>ix.area(id)?.area||'';
 return nodes.map(n=>{
  if(!Object.hasOwn(n,'placementUnder')||!(n.parent&&name(n.parent)===name(n.id)||!ix.map.has(n.placementUnder)||name(n.placementUnder)!==name(n.id)||branch(n.id,ix.groups).has(n.placementUnder)))return n;
  const {placementUnder,...rest}=n;return rest;
 });
}
function gatherAreas(nodes){
 const ix=moveIndex(nodes),heads=new Map(),size=n=>{let c=0;for(const id of branch(n.id,ix.groups))if(ix.map.get(id).code)c++;return c};
 for(const n of nodes){
  const area=n.code&&ix.area(n.id)?.area;if(!area)continue;
  let up=ix.map.get(n.parent);while(up&&!up.code)up=ix.map.get(up.parent);
  if(up&&ix.area(up.id)?.area===area)continue;
  if(!heads.has(area))heads.set(area,[]);heads.get(area).push(n);
 }
 const under=new Map();
 for(const list of heads.values()){
  if(list.length<2||!list.some(n=>n.parent===null))continue;
  const main=list.map(n=>[n,size(n)]).sort((a,b)=>b[1]-a[1])[0][0];
  for(const n of list)if(n!==main&&n.parent===null&&!n.placementUnder&&!n.below)under.set(n.id,main.id);
 }
 return under.size?nodes.map(n=>under.has(n.id)?{...n,placementUnder:under.get(n.id)}:n):nodes;
}
// 一个车间经某台设备接到另一个车间，而它下面三分之二以上的设备都接在另一台上时，那台才是核心：
// 核心画在车间最上面，入口设备排在核心下面，另画一根线接到别的车间（和最初的 DWG 一样）
function plantCores(nodes){
 const ix=moveIndex(nodes),plantOf=plantLookup(nodes),plant=id=>plantOf(ix.area(id)?.area),size=n=>[...branch(n.id,ix.groups)].filter(id=>ix.map.get(id).code).length;
 return nodes.flatMap(n=>{
  if(!n.code||!plant(n.id)||!plant(n.parent)||plant(n.id)===plant(n.parent))return [];
  const core=(ix.groups.get(n.id)||[]).find(c=>c.code&&plant(c.id)===plant(n.id)&&ix.area(c.id)?.area!==ix.area(n.id)?.area&&size(c)*3>size(n)*2);
  if(core)return [{entry:n,core}];
  // 没有这样的核心，而上联又在别的车间中间：入口设备自己画在本车间最上面，不然两个车间会上下叠在一起
  const up=ix.map.get(n.parent),deep=up.parent&&plant(up.parent)===plant(up.id)&&ix.area(up.parent)?.area!==ix.area(up.id)?.area;
  const own=branch(n.id,ix.groups),whole=!nodes.some(x=>x.code&&!own.has(x.id)&&ix.area(x.id)?.area===ix.area(n.id)?.area);
  return deep&&whole&&PLANTS.indexOf(plant(n.id))>PLANTS.indexOf(plant(up.id))?[{entry:n,core:n}]:[];
 });
}
// 入口设备和上联的其他下级是同一级：排在同一水平线上，接在同一根横线上。
// 核心自己的横线抬高 LIFT，两根横线分开；哪边的下排偏高就把哪边往下放
function joinPlants(layout,from,to,core){
 const LIFT=40,{cards,segments,dots,zones,plants,cardWidth:w}=layout,mid=c=>c.x+w/2,low=c=>c.y-c.height;
 const mine=new Set([core]);for(const c of mine){for(const x of c.branches)mine.add(x);for(const x of cards)if(x.zoneName&&x.zoneName===c.zoneName)mine.add(x)}
 if(mine.has(from)||!mine.has(to))return false;
 const wires=new Set([...mine].flatMap(c=>wiresBelow(segments,mid(c),low(c)))),names=new Set([...mine].map(c=>c.zoneName));
 const railOf=c=>segments.find(s=>s[0]===s[2]&&s[0]===mid(c)&&Math.min(s[1],s[3])===c.y),top=s=>Math.max(s[1],s[3]);
 const own=wiresBelow(segments,mid(from),low(from)),peer=cards.filter(c=>!mine.has(c)&&c.parent===from.n.id&&c.zoneName!==from.zoneName&&own.includes(railOf(c))).sort((a,b)=>b.y-a.y||b.x-a.x)[0];
 if(!peer||!railOf(to))return false;
 const x=mid(to)-LIFT,start=Math.max(...own.filter(s=>s[1]===s[3]&&s[1]===top(railOf(peer))).flatMap(s=>[s[0],s[2]]),mid(peer));
 const foot=c=>{const z=zones.find(z=>z.name===c.zoneName);return z?z.y-z.h:low(c)},railA=top(railOf(peer)),railB=top(railOf(to));
 if(start>=x||railA>foot(from))return false; // 横线在上联自己的区域里面，不能直接接出来
 const lower=(core,y,by,rail,railBy)=>{ // 一边 y 及以下的整排往下移 by，区域外的横线 rail 移 railBy
  if(!by)return;
  const move=v=>v<=y?v-by:v===rail?v-railBy:v,on=(s,d)=>d[0]>=Math.min(s[0],s[2])&&d[0]<=Math.max(s[0],s[2])&&d[1]>=Math.min(s[1],s[3])&&d[1]<=Math.max(s[1],s[3]);
  for(const d of dots)if(segments.some(s=>wires.has(s)&&on(s,d))===core)d[1]=move(d[1]);
  const stay=new Set(cards.filter(c=>mine.has(c)===core&&c.y>y).map(c=>c.zoneName));
  for(const c of cards)if(mine.has(c)===core&&c.y<=y)c.y-=by;
  for(const z of zones)if(names.has(z.name)===core&&!stay.has(z.name))z.y-=by;
  for(const s of segments)if(wires.has(s)===core){s[1]=move(s[1]);s[3]=move(s[3])}
 };
 const need=to.y-peer.y;
 if(need<LIFT){const by=LIFT-need;lower(false,peer.y,by,railA,by)}
 const by=to.y-peer.y;lower(true,to.y,by,railB>foot(core)?null:railB,by-LIFT);
 const rail=top(railOf(peer));
 segments.push([start,rail,x,rail],[x,rail,x,to.y]);dots.push([start,rail]);
 const bottom=Math.min(...zones.map(z=>z.y-z.h))-PLANT_PAD-40;for(const p of plants)p.h=p.y-bottom;
 layout.ymin=Math.min(layout.ymin,bottom);
 return true;
}
// 区域的所属车间画在它上联的左边时（例如上联在二车间、归一车间），排到自己车间最上面那台的下面，连线另画
function awayAreas(nodes,ix,entries){
 const plantOf=plantLookup(nodes),out=new Map(),plant=id=>plantOf(ix.area(id)?.area),rank=p=>p?PLANTS.indexOf(p):PLANTS.length;
 for(const n of nodes){
  const p=n.code&&n.parent&&plant(n.id);if(!p||entries.has(n.id)||ix.area(n.parent)?.area===ix.area(n.id)?.area||rank(p)>=rank(plant(n.parent)))continue;
  const own=branch(n.id,ix.groups),size=x=>[...branch(x.id,ix.groups)].filter(id=>ix.map.get(id).code).length;
  const home=nodes.filter(x=>x.code&&plant(x.id)===p&&!own.has(x.id)&&(!x.parent||plant(x.parent)!==p)).map(x=>[size(x),x]).sort((a,b)=>b[0]-a[0])[0]?.[1];
  if(home)out.set(n.id,home.id);
 }
 return out;
}
// late：先不画绕行的线，等两个车间对齐以后再画
function layoutDrawing(nodes,photos,viewLang=0,late){
 const cores=plantCores(nodes);
 if(cores.length){
  const up=new Map(cores.flatMap(({entry,core})=>entry===core?[[core.id,null]]:[[entry.id,core.id],[core.id,null]]));
  // 入口设备排在同级最左边，靠近上联所在的车间
  const entry=n=>cores.some(c=>c.entry.id===n.id),ordered=[...nodes.filter(entry),...nodes.filter(n=>!entry(n))];
  const routes=[],layout=layoutDrawing(ordered.map(n=>{if(!up.has(n.id))return n;const {placementUnder,below,...rest}=n;return {...rest,parent:up.get(n.id)}}),photos,viewLang,routes);
  const cards=new Map(layout.cards.map(c=>[c.n.id,c]));
  const apart=[];
  for(const {entry,core} of cores){
   const from=cards.get(entry.parent),to=cards.get(entry.id);cards.get(core.id).n=core;to.n=entry;
   if(from&&(entry===core||!joinPlants(layout,from,to,cards.get(core.id))))apart.push([from,to,from.x<to.x?-40:40]);
  }
  for(const [a,b,dx] of [...routes,...apart])routeAcross(layout,a,b,dx);
  return layout;
 }
 if(nodes.some(n=>n.pool||n.areaSlot))nodes=nodes.filter(n=>!n.pool&&!n.areaSlot);
 nodes=dropOldPins(nodes);nodes=gatherAreas(nodes);
 const ix=moveIndex(nodes),entries=areaEntries(nodes,ix);
 const away=awayAreas(nodes,ix,entries);
 if(away.size||entries.size||nodes.some(n=>Object.hasOwn(n,'placementUnder')||n.below&&(ix.groups.get(n.id)||[]).some(c=>c.code)&&(ix.area(n.below)?.area||'')===(ix.area(n.id)?.area||'')))return arrangeTopology(nodes,photos,viewLang,ix,entries,late,away);
 const original=layoutBase(nodes,photos,viewLang);
 if(!nodes.some(n=>n.below))return original;
 const cards=new Map(original.cards.map(c=>[c.n.id,c])),under=new Map(),pinned=new Set();
 for(const node of nodes){
  if(!cards.has(node.id)||!cards.has(node.below))continue;
  const anchor=cards.get(node.below).n;
  if((ix.area(node.id)?.area||'')!==(ix.area(anchor.id)?.area||''))continue;
  const seen=new Set([node.id]);let next=anchor;
  while(next&&!seen.has(next.id)){seen.add(next.id);next=cards.get(next.below)?.n}
  if(next)continue;
  if(!under.has(anchor.id))under.set(anchor.id,[]);
  under.get(anchor.id).push(node.id);pinned.add(node.id);
 }
 if(!pinned.size)return original;
 const stacks=new Map(),padding=new Map(),byId=new Map(nodes.map(n=>[n.id,n]));
 for(const [id] of under){
  if(pinned.has(id))continue;
  const stack=[];
  function append(k){for(const child of under.get(k)||[]){stack.push(cards.get(child));append(child)}}
  append(id);stacks.set(id,stack);padding.set(id,stack.reduce((sum,c)=>sum+24+c.height,0));
 }
 const detached=[];
 const baseNodes=nodes.flatMap(n=>{
  let owner=n;while(owner&&!cards.has(owner.id))owner=byId.get(owner.parent);
  if(owner&&pinned.has(owner.id))return [];
  if(pinned.has(n.parent)){detached.push(n);return [{...n,parent:null}]}
  return [n];
 });
 const result=layoutBase(baseNodes,photos,viewLang,padding);
 const placed=new Map(result.cards.map(c=>[c.n.id,c])),w=result.cardWidth;
 const segment=(x,y,a,b)=>{if(x!==a||y!==b)result.segments.push([x,y,a,b])};
 for(const [id,stack] of stacks){
  const root=placed.get(id);if(!root)continue;
  const bottom=root.y-root.height;
  root.height-=padding.get(id);
  let y=root.y-root.height;
  for(const card of stack){
   card.x=root.x;card.y=y-24;card.zoneName=root.zoneName;
   result.cards.push(card);placed.set(card.n.id,card);y=card.y-card.height;
  }
  // Carry pre-existing links past the new cards in the side gutter.
  if(root.branches.length){
   const x=root.x+w/2,side=root.x+w+7,top=root.y-root.height-5;
   for(const s of result.segments){
    if(s[0]===x&&s[1]===bottom&&s[2]===x&&s[3]<bottom)s[1]-=5;
   }
   segment(x,top+5,x,top);segment(x,top,side,top);segment(side,top,side,bottom-5);segment(side,bottom-5,x,bottom-5);
  }
 }
 for(const n of [...nodes.filter(n=>pinned.has(n.id)),...detached]){
  const a=placed.get(n.parent),b=placed.get(n.id);if(!a||!b)continue;
  const ax=a.x+w/2,bx=b.x+w/2,ay=a.y-a.height;
  if(ax===bx&&Math.abs(ay-b.y-24)<0.001){segment(ax,ay,bx,b.y);continue}
  const side=a.x+w+10, approach=b.y+9;
  segment(a.x+w,a.y-9,side,a.y-9);segment(side,a.y-9,side,approach);segment(side,approach,bx,approach);segment(bx,approach,bx,b.y);
 }
 return result;
}
// 区域归哪个车间看区域设置里的“所属车间”（areaPlant：一车间 / 二车间 / 不归车间），和区域名无关（用户 2026-12-25）。
// 以前的数据没有这一项，按区域名开头的“一车间”“二车间”判断；不归车间的区域不画大框
const PLANT_TITLE={'一车间':['一车间','Workshop 1','Pogon 1'],'二车间':['二车间','Workshop 2','Pogon 2']};
const PLANTS=Object.keys(PLANT_TITLE),PLANT_NONE='不归车间',plantByName=a=>PLANTS.find(p=>String(a||'').startsWith(p))||'';
function plantLookup(nodes){
 const set=new Map();for(const n of nodes)if(n.area&&n.areaPlant&&!set.has(n.area))set.set(n.area,n.areaPlant);
 return a=>{const p=set.get(a)??plantByName(a);return p===PLANT_NONE?'':p};
}
// 区域设置里显示和保存的值；没设过又看不出来的，当作不归车间
const areaPlant=(a,nodes=data)=>plantLookup(nodes)(a)||PLANT_NONE;
// 同一车间里排在哪一排（areaRow：主流程 / 辅助区域，用户 2026-12-25）：主流程排在中间，辅助区域排在它们下面。
// 没设过的按主流程；新建区域默认辅助区域
const ROW_MAIN='主流程',ROW_AUX='辅助区域';
function rowLookup(nodes){
 const set=new Map();for(const n of nodes)if(n.area&&n.areaRow&&!set.has(n.area))set.set(n.area,n.areaRow);
 return a=>set.get(a)===ROW_AUX?ROW_AUX:ROW_MAIN;
}
const areaRow=(a,nodes=data)=>rowLookup(nodes)(a);
const PLANT_GAP=150,PLANT_PAD=36,PLANT_HEAD=84;
function layoutBase(nodes,photos,viewLang=0,padding=new Map()){
 const plantOf=plantLookup(nodes),plantRank=a=>{const i=PLANTS.indexOf(plantOf(a));return i<0?PLANTS.length:i};
 const groups=new Map(),cards=[],cardWidth=230,gap=24;
 for(const n of nodes){if(!groups.has(n.parent))groups.set(n.parent,[]);groups.get(n.parent).push(n)}
 function wrap(text,width,height){
  const lines=[];let line='',used=0;
  for(const ch of String(text).replace(/[\r\n\t]+/g,' ')){
   const size=height*(ch.codePointAt(0)>255?1.14:0.86);
   if(line&&used+size>width){lines.push(line);line='';used=0}line+=ch;used+=size;
  }
  if(line)lines.push(line);return lines;
 }
 function make(n,depth,parent){
  const children=groups.get(n.id)||[],branches=[],entries=[],lines=[];
  const isEntry=item=>item.ip&&!item.code&&!groups.has(item.id);
  for(const child of children){
   if(isEntry(child))entries.push(child);
   else if(child.id.includes('-group-')&&!child.code&&!child.ip&&(groups.get(child.id)||[]).every(isEntry))entries.push(child,...(groups.get(child.id)||[]));
   else branches.push(make(child,depth+1,n.id));
  }
  const pictures=[n,...entries].flatMap(owner=>photoRefs(owner).map(id=>{
   const info=customPhotos.get(id)??photos[id];
   return info?{...info,id,nodeId:owner.id}:null;
  }).filter(Boolean));
  const photo=pictures[0];let offset=4;
  function add(text,h,x,layer,id=n.id){
   for(const part of wrap(text,cardWidth-x-6,h)){offset+=h*1.43;lines.push({text:part,h,x,offset,layer,id})}
  }
  add((n.code?n.code+'  ':'')+(n.ip?label(n):n.name),4.4,6,'TOPO_TITLE');
  const subtitle=viewLang===2?branchSerbian(n):n.en;
  if((n.code||!n.ip)&&subtitle&&subtitle!==n.name)add(subtitle,3.1,6,'TOPO_TEXT');
  const rule=offset+4,photoTop=rule+4,bodyX=photo?80:6;offset=rule+2;
  if(n.ip)add(n.ip,3.5,bodyX,'TOPO_IP');
  for(const item of entries){
   offset+=2;
   if(item.ip)add(item.ip,3.5,bodyX,'TOPO_IP',item.id);
   if(label(item)!==item.ip)add(label(item),3.25,bodyX,item.ip?'TOPO_TEXT':'TOPO_TITLE',item.id);
  }
  const height=Math.max(offset+6,photo?photoTop+57*pictures.length:0,22)+(padding.get(n.id)||0);
  
  const card={n,parent,depth,branches,lines,rule,bodyX,photoTop,photo,pictures,height};cards.push(card);return card;
 }
 const roots=(groups.get(null)||[]).map(n=>make(n,0,null));
 const segments=[],dots=[],zones=[];
 const blockGap=52,levelGap=46,rowOf=rowLookup(nodes),helper=b=>rowOf(b.name)===ROW_AUX;
 function line(x,y,u,v){if(x!==u||y!==v)segments.push([x,y,u,v])}

 // Ordered, disjoint subtree intervals reserve a clear vertical column for every drop.
 function pack(items,space){
  let cursor=0;
  return items.map(item=>{const x=cursor-item.lo;cursor=x+item.hi+space;return {item,x}});
 }
 // 同一区域并排的入口设备合成一个区域框，按原来的先后从左到右
 function workshops(cards,inherited){
  const ids=new Set(cards.map(c=>c.n.id)),more=new Map();
  for(const c of cards)if(ids.has(c.n._beside)){if(!more.has(c.n._beside))more.set(c.n._beside,[]);more.get(c.n._beside).push(c)}
  return cards.filter(c=>!ids.has(c.n._beside)).map(c=>workshop(c,inherited,cards.filter(x=>x===c||more.get(c.n.id)?.includes(x))));
 }
 // 一车间在左、二车间在右；有线相连的两个区域挨着放
 function sortRemote(remote,name){
  const area=c=>c.n.area||name;remote.sort((a,b)=>plantRank(area(a))-plantRank(area(b)));
  for(const from of new Set(remote.filter(c=>c.n._from).map(c=>c.n._from))){
   const to=new Set(remote.filter(c=>c.n._from===from).map(area)),moved=remote.filter(c=>to.has(area(c)));
   if(to.has(from)||!remote.some(c=>area(c)===from))continue;
   const rest=remote.filter(c=>!to.has(area(c))),at=rest.findLastIndex(c=>area(c)===from)+1;
   remote.splice(0,remote.length,...rest.slice(0,at),...moved,...rest.slice(at));
  }
 }
 // 同级区域排在同一排，框顶和每一级设备都对齐
 function alignRows(blocks){
  const heights=[];for(const b of blocks)for(const c of b.members)heights[c.localDepth]=Math.max(heights[c.localDepth]||0,c.height);
  const rows=[];let row=Math.min(...blocks.map(b=>b.rows[0]));
  for(const height of heights){rows.push(row);row-=height+levelGap}
  for(const b of blocks){for(const c of b.members)c.my=rows[c.localDepth];b.rows=rows;b.h=18+Math.max(...b.members.map(c=>-c.my+c.height))}
 }
 function workshop(root,inherited,heads){
  const name=root.n.area||inherited||'',members=[],feeds=[],heights=[];
  function measure(c,level){
   members.push(c);c.zoneName=name;c.zoneEn=c.n.areaEn||root.n.areaEn||name;c.localDepth=level;
   heights[level]=Math.max(heights[level]||0,c.height);
   const local=[],remote=[];
   const fold=c.branches.length>4&&c.branches.every(x=>!x.branches.length&&(x.n.area||name)===name)?Math.ceil(c.branches.length/2):0;
   for(const [i,child] of c.branches.entries()){
    if((child.n.area||name)===name){measure(child,level+(fold&&i>=fold?2:1));local.push(child)}
    else remote.push(child);
   }
   sortRemote(remote,name);
   // Continue the outgoing workshop trunk in the source device's own column.
   if(remote.length){
    c.outlet={lo:-12,hi:12,remote:workshops(remote,name)};
    local.splice(Math.ceil(local.length/2),0,c.outlet);feeds.push(c.outlet);
   }
   c.slots=pack(fold?local.slice(0,fold):local,gap);
   if(fold)local.slice(fold).forEach((item,i)=>c.slots.push({item,x:c.slots[i].x+(cardWidth+gap)/2}));
   const anchor=c.outlet?c.slots.find(s=>s.item===c.outlet).x:
    c.slots.length?(c.slots[0].x+c.slots[fold?fold-1:c.slots.length-1].x)/2:0;
   for(const s of c.slots)s.x-=anchor;
   c.lo=Math.min(-cardWidth/2,...c.slots.map(s=>s.x+s.item.lo));
   c.hi=Math.max(cardWidth/2,...c.slots.map(s=>s.x+s.item.hi));
  }
  const upper=heads.filter(c=>!c.n._lower),lower=heads.filter(c=>c.n._lower);
  for(const c of upper)measure(c,0);
  const row0=pack(upper,gap),origin=row0.find(s=>s.item===root).x;
  if(lower.length){
   const level=heights.length,busy=members.some(c=>c.outlet);
   for(const c of lower)measure(c,level);
   const row1=pack(lower,gap),l0=row0[0].x+row0[0].item.lo,h0=row0.at(-1).x+row0.at(-1).item.hi,l1=row1[0].x+row1[0].item.lo,h1=row1.at(-1).x+row1.at(-1).item.hi;
   const move=busy?h0+gap-l1:(l0+h0-l1-h1)/2; // 主设备还有线往下走时，放到它右边
   for(const s of row1)row0.push({item:s.item,x:s.x+move});
  }
  const rows=[];let row=-32;
  for(const height of heights){rows.push(row);row-=height+levelGap}
  function position(c,x){
   c.mx=x;c.my=rows[c.localDepth];
   for(const s of c.slots){
    if(s.item===c.outlet){s.item.x=x+s.x;s.item.owner=c}
    else position(s.item,x+s.x);
   }
  }
  for(const s of row0)position(s.item,s.x-origin);
  const b={root,heads,name,members,rows,feeds,left:Math.min(...heads.map(c=>c.mx+c.lo))-16,right:Math.max(...heads.map(c=>c.mx+c.hi))+16,h:18+Math.max(...members.map(c=>-c.my+c.height))};
  const titleWidth=Math.max(50,upper[0].mx-b.left-20);
  b.titleLines=wrap(areaTitle(name,root.n.areaEn,root.n.areaSr,viewLang)||'',titleWidth,7);
  const extraHeader=Math.max(0,b.titleLines.length*10+12-32);
  if(extraHeader){for(const c of members)c.my-=extraHeader;for(let i=0;i<rows.length;i++)rows[i]-=extraHeader;b.h+=extraHeader}
  b.lo=b.left;b.hi=b.right;
  feeds.sort((a,b)=>a.x-b.x);
  let previousRight=-Infinity;
  for(const f of feeds){
   const aux=f.remote.filter(b=>helper(b)&&plantOf(b.name)===plantOf(name)),main=f.remote.filter(b=>!aux.includes(b)),third=aux.length&&main.some(b=>plantOf(b.name)===plantOf(name));
   const row=pack(third?main:f.remote,blockGap);
   const home=plantOf(name),own=row.filter(s=>plantOf(s.item.name)===home);
   const drops=(list=row)=>list.flatMap(s=>s.item.heads.filter(c=>c===s.item.root||!c.n._layoutOnly).map(c=>s.x+c.mx));
   const mid=own.length?own:row,centre0=(Math.min(...drops(mid))+Math.max(...drops(mid)))/2;
   // 往第三排的线从两个区域之间的空隙直着下去
   const gaps=third?(own.length>1?own.slice(1).map(s=>s.x+s.item.lo-blockGap/2):[own[0].x+own[0].item.hi+blockGap/2]):[],centre=third?gaps.reduce((a,b)=>Math.abs(b-centre0)<Math.abs(a-centre0)?b:a):centre0;
   const firstLeft=row[0].x+row[0].item.lo;
   const shift=Math.max(f.x-centre,previousRight+blockGap-firstLeft);
   for(const slot of row)slot.x+=shift;
   if(third){
    f.gap=centre+shift;const line=pack(aux,blockGap),l=line[0].x+line[0].item.lo,h=line.at(-1).x+line.at(-1).item.hi,L=own[0].x+own[0].item.lo,H=Math.max(...own.map(s=>s.x+s.item.hi));
    const at=Math.max(L-l,Math.min(H-h,f.gap-(l+h)/2));for(const s of line)s.x+=at;f.third=line;
   }
   // 别的车间排在右边，和本车间隔开
   let edge=Math.max(b.hi,previousRight,...own.map(s=>s.x+s.item.hi),...(f.third||[]).map(s=>s.x+s.item.hi)),last=home;
   for(const slot of row){const p=plantOf(slot.item.name);if(p===home)continue;
    slot.x=edge+(p===last?blockGap:PLANT_GAP)-slot.item.lo;edge=slot.x+slot.item.hi;last=p;
   }
   f.targets=row;f.low=Math.min(f.x,...drops());f.high=Math.max(f.x,...drops());
   const all=[...row,...(f.third||[])];previousRight=Math.max(...all.map(s=>s.x+s.item.hi));
   b.lo=Math.min(b.lo,...all.map(s=>s.x+s.item.lo));b.hi=Math.max(b.hi,previousRight);
  }
  // Right-shifted target groups remain in order. When their bus intervals overlap,
  // terminate the right-hand source above the left-hand bus, in a separate row.
  for(let i=feeds.length-1;i>=0;i--){
   const f=feeds[i];f.track=0;
   for(const other of feeds.slice(i+1))if(f.high>=other.low&&other.high>=f.low)f.track=Math.max(f.track,other.track+1);
  }
  return b;
 }
 const framed=nodes.some(n=>plantOf(n.area)),forest=workshops(roots,'');
 if(framed){const next=forest.flatMap(b=>b.feeds.flatMap(f=>f.targets.map(s=>s.item)));if(next.length)alignRows(next);const low=forest.flatMap(b=>b.feeds.flatMap(f=>(f.third||[]).map(s=>s.item)));if(low.length)alignRows(low)}
 // A single child in the same column needs only one vertical stroke.
 function fanout(x,y,rail,ends){
  if(ends.length===1&&ends[0].x===x){
   if(ends[0].y!==null)line(x,y,x,ends[0].y);
   return y;
  }
  line(x,y,x,rail);
  const xs=[...new Set([x,...ends.map(end=>end.x)])].sort((a,b)=>a-b);
  for(let i=1;i<xs.length;i++)line(xs[i-1],rail,xs[i],rail);
  for(const end of ends)if(end.y!==null)line(end.x,rail,end.x,end.y);
  for(let i=0;i<xs.length;i++){
   const n=xs[i],degree=Number(i>0)+Number(i<xs.length-1)+Number(n===x)+Number(ends.some(e=>e.x===n));
   if(degree>=3)dots.push([n,rail]);
  }
  return rail;
 }
 function place(b,x,top,hasParent){
  const bottom=top-b.h,childTop=bottom-(framed?104:76)-16*Math.max(0,...b.feeds.map(f=>f.track));
  if(b.name)zones.push({name:b.name,titleLines:b.titleLines,x:x+b.left,y:top,w:b.right-b.left,h:b.h,
   inlets:hasParent?b.heads.filter(c=>!c.n._layoutOnly).map(c=>x+c.mx):[],outlets:b.feeds.filter(f=>f.targets.some(s=>s.item.heads.some(c=>!c.n._layoutOnly))).map(f=>x+f.x)});
  for(const c of b.members){
   c.x=x+c.mx-cardWidth/2;c.y=top+c.my;
   if(!c.slots.length)continue;
   const ends=c.slots.filter(s=>s.item===c.outlet?s.item.remote.some(b=>b.heads.some(h=>!h.n._layoutOnly)):!s.item.n._layoutOnly).map(s=>({x:x+c.mx+s.x,y:s.item===c.outlet?null:top+s.item.my}));
   if(!ends.length)continue;
   const rail=top+(b.rows[c.localDepth+1]??(c.my-c.height-levelGap))+levelGap/2;
   const from=fanout(x+c.mx,c.y-c.height,rail,ends);
   if(c.outlet)c.outlet.from=from;
  }
  for(const f of b.feeds){
   const ends=f.targets.flatMap(s=>s.item.heads.filter(c=>!c.n._layoutOnly).map(c=>({x:x+s.x+c.mx,y:childTop+c.my})));
   if(f.third)ends.push({x:x+f.gap,y:null});
   if(ends.length)fanout(x+f.x,f.from,bottom-(framed?44:30)-f.track*16,ends);
   const lows=f.targets.map(s=>{const from=zones.length;place(s.item,x+s.x,childTop,true);return plantOf(s.item.name)===plantOf(b.name)?zones.slice(from):[]}).flat();
   if(f.third){
    const top3=Math.min(...lows.map(z=>z.y-z.h))-104; // 中间一排连同它们下面的区域都排完，再往下排
    fanout(x+f.gap,bottom-44-f.track*16,top3+60,f.third.flatMap(s=>s.item.heads.filter(c=>!c.n._layoutOnly).map(c=>({x:x+s.x+c.mx,y:top3+c.my}))));
    for(const s of f.third)place(s.item,x+s.x,top3,true);
   }
  }
 }
 forest.sort((a,b)=>plantRank(a.name)-plantRank(b.name));
 let push=0,before;
 for(const s of pack(forest,blockGap)){
  if(before!==undefined&&before!==plantOf(s.item.name))push+=PLANT_GAP-blockGap;before=plantOf(s.item.name);
  place(s.item,s.x+push+(framed?PLANT_PAD:0),framed?-30-PLANT_HEAD:-30,false);
 }
 let plants=PLANTS.flatMap(name=>{const z=zones.filter(z=>plantOf(z.name)===name);if(!z.length)return [];
  const x=Math.min(...z.map(z=>z.x))-PLANT_PAD,top=Math.max(...z.map(z=>z.y)),y=top+(top>-30-PLANT_HEAD-1?PLANT_HEAD:PLANT_HEAD+76);
  return [{name,x,y,w:Math.max(...z.map(z=>z.x+z.w))+PLANT_PAD-x,h:y-Math.min(...z.map(z=>z.y-z.h))+PLANT_PAD+40}]});
 if(plants.length>1&&plants[0].x+plants[0].w>plants[1].x)plants=[]; // 两个车间的区域互相夹着（上联接乱了）时框会压在一起，就不画框
 const xmax=Math.max(cardWidth,...plants.map(p=>p.x+p.w),...cards.map(c=>c.x+cardWidth),...zones.map(z=>z.x+z.w));
 const ymin=Math.min(-30,...plants.map(p=>p.y-p.h),...cards.map(c=>c.y-c.height),...zones.map(z=>z.y-z.h));
 return {cards,cardWidth,segments,dots,zones,plants,xmax,ymin};
}
function drawingPhotoBox(c,p,i){
 const scale=Math.min(64/p.width,53/p.height);
 const w=p.width*scale,h=p.height*scale;
 return {x:c.x+6+(64-w)/2,y:c.y-c.photoTop-i*57-h,w,h,scale};
}
function buildTopologyDrawing(nodes,photos){
 const layout=layoutDrawing(nodes,photos),{cardWidth,xmax,ymin}=layout;
 const imageEntries=[],imageObjects=[],entities=[];
 let handle=4096;
 const alloc=()=>(handle++).toString(16).toUpperCase();
 const tags=(...pairs)=>pairs.join('\r\n')+'\r\n';
 const round=n=>Number(n.toFixed(5));
 function geometry(type,layer,body,k){entities.push(tags(0,type,5,alloc(),330,'29',100,'AcDbEntity',8,layer,...(k?[62,LINK_ACI[k],420,parseInt(LINK_COLOR[k].slice(1),16)]:[]))+body)}
 function line(x1,y1,x2,y2,layer,k){geometry('LINE',layer,tags(100,'AcDbLine',10,round(x1),20,round(y1),30,0,11,round(x2),21,round(y2),31,0),k)}
 function textAt(s,x,y,h,layer){
  const literal=String(s).replace(/[\x00-\x1f\x7f]/g,' ');
  geometry('TEXT',layer,tags(100,'AcDbText',10,round(x),20,round(y),30,0,40,h,1,literal,7,'Standard',100,'AcDbText'));
 }
 function imageAt(card,p,i){
  const {width:w,height:h,file}=p,{x,y,scale}=drawingPhotoBox(card,p,i);
  const entity=alloc(),def=alloc(),reactor=alloc(),owner='5F';
  entities.push(tags(0,'IMAGE',5,entity,330,'29',100,'AcDbEntity',8,'TOPO_PHOTO',100,'AcDbRasterImage',90,0,10,round(x),20,round(y),30,0,11,scale,21,0,31,0,12,0,22,scale,32,0,13,w,23,h,340,def,70,3,280,0,281,50,282,50,283,0,360,reactor,71,1,91,2,14,-0.5,24,-0.5,14,w-0.5,24,h-0.5,290,0));
  imageEntries.push(tags(3,'PHOTO_'+def,350,def));
  imageObjects.push(tags(0,'IMAGEDEF',5,def,102,'{ACAD_REACTORS',330,owner,330,reactor,102,'}',330,owner,100,'AcDbRasterImageDef',90,0,1,'photos\\'+file,10,w,20,h,11,1,21,1,280,1,281,0),
   tags(0,'IMAGEDEF_REACTOR',5,reactor,330,entity,100,'AcDbRasterImageDefReactor',90,2,330,entity));
 }
 function frameAt(c){
  const {x,y,height}=c,right=x+cardWidth;
  geometry('LWPOLYLINE','TOPO_FRAME',tags(100,'AcDbPolyline',90,4,70,1,10,x,20,round(y),10,right,20,round(y),10,right,20,round(y-height),10,x,20,round(y-height)));
 }
 function dotAt(x,y,k){geometry('CIRCLE','TOPO_LINK',tags(100,'AcDbCircle',10,round(x),20,round(y),30,0,40,1.3),k)}
 plotDrawing(layout,{textAt,line,imageAt,frameAt,dotAt});
 Object.keys(LINK_KEY).forEach((k,i)=>{const x=420+i*150;line(x,3,x+30,3,'TOPO_LINK',k);textAt(copy[LINK_KEY[k]].slice(0,2).join(' / '),x+36,0,7,'TOPO_TITLE')}); // 图例
 const values={ENTITIES:entities.join(''),IMAGE_ENTRIES:imageEntries.join(''),IMAGE_OBJECTS:imageObjects.join(''),NEXT_HANDLE:alloc(),XMAX:xmax,YMIN:round(ymin),CX:round(xmax/2),CY:round((8+ymin)/2),VIEW_HEIGHT:round(Math.max(8-ymin,xmax/1.4)*1.12),IMAGE_COUNT:imageEntries.length};
 return drawingTemplate.replace(/@@(\w+)@@/g,(_,k)=>String(values[k]));
}
// ---- 上联是网线还是光纤（用户 2026-12-26，颜色和网络拓扑图一致） ----
// 设备的 cable = 手动选的类型；没选过的按规则：上联在别的区域 = 光纤，同一区域 = 网线。换了上联就重新按规则来（save 里清掉）。
const LINK_COLOR={copper:'#2f6fc0',fiber:'#c68a00',pending:'#c4352b'},LINK_ACI={copper:5,fiber:40,pending:1};
const LINK_KEY={copper:'cableCopper',fiber:'cableFiber',pending:'cablePending'};
const cableKind=(set,sameArea)=>LINK_COLOR[set]?set:sameArea?'copper':'fiber';
// 排好版的连线按两台设备之间实际走的路径上色。几台共用的一段：有光纤画光纤，其次网线。
function colourWires({cards,cardWidth,segments,dots}){
 const E=1e-3,eq=(a,b)=>Math.abs(a-b)<E,key=(x,y)=>x.toFixed(2)+','+y.toFixed(2),pts=segments.flatMap(s=>[[s[0],s[1]],[s[2],s[3]]]);
 const pieces=[],graph=new Map(),link=(k,o)=>{if(!graph.has(k))graph.set(k,[]);graph.get(k).push(o)};
 for(const [a,b,c,d] of segments){
  const on=pts.filter(([x,y])=>eq(a,c)?eq(x,a)&&y>Math.min(b,d)-E&&y<Math.max(b,d)+E:eq(y,b)&&x>Math.min(a,c)-E&&x<Math.max(a,c)+E).sort((p,q)=>p[0]-q[0]||p[1]-q[1]);
  for(let i=1;i<on.length;i++){const p=on[i-1],q=on[i];if(eq(p[0],q[0])&&eq(p[1],q[1]))continue;const w={p,q,kinds:new Set()};pieces.push(w);link(key(...p),[key(...q),w]);link(key(...q),[key(...p),w])}
 }
 const byId=new Map(cards.map(c=>[c.n.id,c]));
 for(const c of cards){
  const p=byId.get(c.n.parent)||byId.get(c.parent);if(!p)continue;
  const at=(z,ys)=>[...graph.keys()].filter(k=>{const [x,y]=k.split(',').map(Number);return x>z.x-.02&&x<z.x+cardWidth+.02&&ys(y,z)}),top=(y,z)=>Math.abs(y-z.y)<.02,low=(y,z)=>y<z.y-.02&&y>z.y-z.height-.02;
  let hit=null,prev;
  for(const [a,b] of [[top,low],[low,top]]){ // 排版会把车间的主设备提到上联上方，这时线从它下边出去
   const start=at(c,a),goal=new Set(at(p,b));prev=new Map(start.map(k=>[k,null]));const queue=[...start];
   for(const k of queue){if(goal.has(k)){hit=k;break}for(const [n,w] of graph.get(k)||[])if(!prev.has(n)){prev.set(n,[k,w]);queue.push(n)}}
   if(hit!==null)break;
  }
  if(hit===null)continue;
  for(let k=hit;prev.get(k);k=prev.get(k)[0])prev.get(k)[1].kinds.add(cableKind(c.n.cable,c.zoneName===p.zoneName));
 }
 const mix=k=>k.has('fiber')?'fiber':k.has('copper')?'copper':'pending';
 return {lines:pieces.map(w=>[...w.p,...w.q,mix(w.kinds)]),dots:dots.map(([x,y])=>[x,y,mix(new Set((graph.get(key(x,y))||[]).flatMap(([,w])=>[...w.kinds])))])};
}
function plotDrawing({cards,cardWidth,segments,dots,zones,plants=[]},{textAt,line,imageAt,frameAt,dotAt,plantAt}){
 for(const p of plants){
  if(plantAt){plantAt(p);continue}
  const r=p.x+p.w,b=p.y-p.h;for(const l of [[p.x,p.y,r,p.y],[r,p.y,r,b],[r,b,p.x,b],[p.x,b,p.x,p.y]])line(...l,'TOPO_FRAME');
  textAt(PLANT_TITLE[p.name][0],p.x+24,p.y-62,48,'TOPO_TITLE');
 }
 textAt('视频监控网络拓扑图  /  Video Surveillance Network',0,0,7,'TOPO_TITLE');
 function border(x,right,y,ports){
  let start=x;
  for(const p of [...ports].sort((a,b)=>a-b)){
   if(p-3.2>start)line(start,y,p-3.2,y,'TOPO_FRAME');
   start=Math.max(start,p+3.2);
  }
  if(start<right)line(start,y,right,y,'TOPO_FRAME');
 }
 for(const z of zones){
  const r=z.x+z.w,b=z.y-z.h;
  border(z.x,r,z.y,z.inlets);border(z.x,r,b,z.outlets);
  line(z.x,z.y,z.x,b,'TOPO_FRAME');line(r,z.y,r,b,'TOPO_FRAME');
  z.titleLines.forEach((s,i)=>textAt(s,z.x+8,z.y-12-10*i,7,'TOPO_TITLE',null,z.name,i===0));
 }
 const wires=colourWires({cards,cardWidth,segments,dots});
 for(const [a,b,c,d,k] of wires.lines)line(a,b,c,d,'TOPO_LINK',k);
 for(const [x,y,k] of wires.dots)dotAt(x,y,k);
 for(const c of cards){
  frameAt(c);line(c.x,c.y-c.rule,c.x+cardWidth,c.y-c.rule,'TOPO_FRAME');
  if(c.photo){line(c.x+75,c.y-c.rule,c.x+75,c.y-c.height,'TOPO_FRAME');c.pictures.forEach((p,i)=>imageAt(c,p,i))}
  for(const l of c.lines)textAt(l.text,c.x+l.x,c.y-l.offset,l.h,l.layer,l.id);
 }
}

// A stored ZIP keeps the CAD drawing and its relative JPEG references together.
const zipCrcTable=Uint32Array.from({length:256},(_,i)=>{
 let crc=i;
 for(let bit=0;bit<8;bit++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);
 return crc>>>0;
});
function makeDrawingZip(files){
 const encoder=new TextEncoder(),parts=[],directory=[],now=new Date();
 const time=(now.getHours()<<11)|(now.getMinutes()<<5)|(now.getSeconds()>>1);
 const date=((now.getFullYear()-1980)<<9)|((now.getMonth()+1)<<5)|now.getDate();
 let offset=0,centralSize=0;
 for(const {name,bytes} of files){
  const path=encoder.encode(name);
  let crc=0xffffffff;
  for(const byte of bytes)crc=(crc>>>8)^zipCrcTable[(crc^byte)&255];
  crc=(crc^0xffffffff)>>>0;
  const local=new Uint8Array(30),lv=new DataView(local.buffer);
  lv.setUint32(0,0x04034b50,true);lv.setUint16(4,20,true);lv.setUint16(6,0x800,true);
  lv.setUint16(10,time,true);lv.setUint16(12,date,true);lv.setUint32(14,crc,true);
  lv.setUint32(18,bytes.length,true);lv.setUint32(22,bytes.length,true);lv.setUint16(26,path.length,true);
  const central=new Uint8Array(46),cv=new DataView(central.buffer);
  cv.setUint32(0,0x02014b50,true);cv.setUint16(4,20,true);central.set(local.subarray(4,28),6);
  cv.setUint32(42,offset,true);
  parts.push(local,path,bytes);directory.push(central,path);
  offset+=local.length+path.length+bytes.length;centralSize+=central.length+path.length;
 }
 const end=new Uint8Array(22),ev=new DataView(end.buffer);
 ev.setUint32(0,0x06054b50,true);ev.setUint16(8,files.length,true);ev.setUint16(10,files.length,true);
 ev.setUint32(12,centralSize,true);ev.setUint32(16,offset,true);
 return new Blob([...parts,...directory,end],{type:'application/zip'});
}
let exportState='';
function exportNotice(key){
 exportState=key;
 for(const id of ['downloadState','previewStatus'])$(id).textContent=key?t(key):'';
}
async function exportDrawing(){
 if($('downloadDrawing').disabled)return;
 const snapshot=data.slice();
 $('downloadDrawing').disabled=true;exportNotice('preparingCad');notifyAction(null,'preparingCad');
 try{
  await HOST.transfer('camera_cad');
  await new Promise(resolve=>setTimeout(resolve,40));
  const files=[{name:'监控拓扑.dxf',bytes:new TextEncoder().encode(buildTopologyDrawing(snapshot,drawingPhotos))}];
  for(const id of usedPhotoIds(snapshot)){
   files.push({name:'photos/'+photoInfo(id).file,bytes:await photoBytes(id)});
  }
  const name='视频监控拓扑图.zip';
  await downloadFile(makeDrawingZip(files),name);exportNotice('downloadedCad');notifyAction(true,'cadDownload',name);
 }catch(e){console.error(e);exportNotice('downloadError');notifyAction(false,'cadExportFail',t('downloadError'))}
 finally{$('downloadDrawing').disabled=false}
}
$('downloadDrawing').onclick=exportDrawing;
const svg=$('drawingCanvas'),boundsByNode=new Map();
let areaDeviceIds=new Set();
let view,world,drag=null,drawnData=null,drawnLang=-1,areaBounds=new Map(),labelLayer;
function frameArea(name){
 const b=areaBounds.get(name);if(!b)return;
 applyView({x:b.x-12,y:b.y-18,w:b.r-b.x+24,h:b.b-b.y+30});
}
let labelObstacles=[];
function addAreaPencil(parent,name,x,y,size){
 if(window.renderPanel)return;
 const ns='http://www.w3.org/2000/svg';
 const make=tag=>document.createElementNS(ns,tag);
 const button=make('g'),box=make('rect'),icon=make('path'),title=make('title');
 const description=t('areaSettings')+' · '+parentAreaTitle(name);
 button.setAttribute('class','area-pencil');button.setAttribute('data-edit-area',name);
 button.setAttribute('transform','translate('+x+' '+y+') scale('+size/24+')');
 button.setAttribute('role','button');button.setAttribute('tabindex','0');button.setAttribute('aria-label',description);
 title.textContent=description;
 for(const [k,v] of Object.entries({x:0,y:0,width:24,height:24,rx:4}))box.setAttribute(k,v);
 icon.setAttribute('d','M5 19l4-1 10-10-3-3L6 15z M13.8 7.2l3 3');
 button.append(title,box,icon);parent.append(button);
if(!window.renderPanel){ const plus=make('g'),pbox=make('rect'),ptext=make('text'),ptitle=make('title');
 plus.setAttribute('class','area-plus');plus.setAttribute('data-add-area',name);plus.setAttribute('role','button');
 plus.setAttribute('transform','translate('+(x+size*1.08)+' '+y+') scale('+size/24+')');ptitle.textContent=(copy.areaAddDev?t('areaAddDev'):'+')+' · '+parentAreaTitle(name);
 for(const [k,v] of Object.entries({x:0,y:0,width:24,height:24,rx:4}))pbox.setAttribute(k,v);
 for(const [k,v] of Object.entries({x:12,y:18,'text-anchor':'middle','font-size':20,'font-weight':700}))ptext.setAttribute(k,v);ptext.textContent='+';
 plus.append(ptitle,pbox,ptext);parent.append(plus);}
}
function parentAreaTitle(name){
 const b=areaBounds.get(name);
 return b?areaTitle(name,b.en,b.sr):name;
}
function updateAreaLabels(){
 if(!labelLayer||!world||!view)return;
 labelLayer.replaceChildren();
 const px=svg.getScreenCTM()?.a;if(!px)return;
 for(const dot of svg.querySelectorAll('circle'))dot.setAttribute('r',Math.max(1.4,1.7/px));
 if(px>0.65){
  const size=24/px;
  for(const title of svg.querySelectorAll('[data-pencil-anchor]')){
   const box=title.getBBox(),x=box.x+box.width+3/px,y=box.y+box.height/2-size/2;
   if(x+size>=view.x&&x<=view.x+view.w&&y+size>=view.y&&y<=view.y+view.h)
    addAreaPencil(labelLayer,title.getAttribute('data-edit-area'),x,y,size);
  }
  return;
 }
 const occupied=[],gap=2/px;
 const intersects=(a,b)=>a.x<b.r+gap&&a.r>b.x-gap&&a.y<b.b+gap&&a.b>b.y-gap;
 for(const [name,b] of areaBounds){
  const text=areaTitle(name,b.en,b.sr),cut=text.length>10&&/[\u4e00-\u9fff]/.test(text)?text.indexOf("及")+1||Math.ceil(text.length/2):0,rows=cut?[text.slice(0,cut),text.slice(cut)]:[text]; // 名字太长分两行
  const sz=12/px,w=(Array.from(rows.at(-1).length>rows[0].length?rows.at(-1):rows[0]).reduce((v,c)=>v+(c.charCodeAt(0)>255?1:0.56),0)+1.6)*sz+(window.renderPanel?0:51/px),ht=(cut?40:24)/px;
  const mid=(b.x+b.r)/2;
  const minX=view.x+gap,maxX=view.x+view.w-w-gap;
  const xs=[b.x+gap,b.r-w-gap,mid-w/2,b.r+2*gap].map(x=>Math.max(minX,Math.min(maxX,x)));
  const ys=[b.y+gap,b.b+gap,b.y-ht-gap,b.y-2*(ht+gap)];
  let label;
  for(const y of ys){
   for(const x of xs){
    const rect={x,y,r:x+w,b:y+ht};
    if(rect.x<view.x||rect.r>view.x+view.w||rect.y<view.y||rect.b>view.y+view.h||rect.r<b.x||rect.x>b.r&&y!==ys[0])continue;
    if([...areaBounds].some(([k,o])=>k!==name&&!o.blank&&intersects(rect,o)))continue; // 不压到别的区域上，免得看错
    if(occupied.some(p=>intersects(rect,p))||labelObstacles.some(p=>intersects(rect,p)))continue;
    label=rect;break;
   }
   if(label)break;
  }
  if(!label)continue;
  const {x,y}=label;occupied.push(label);
  const ns='http://www.w3.org/2000/svg',g=document.createElementNS(ns,'g'),rect=document.createElementNS(ns,'rect'),txt=document.createElementNS(ns,'text');
  for(const [k,v] of Object.entries({x,y,width:w,height:ht,rx:3/px,fill:'#ffffff',stroke:'#0f6b66','stroke-width':0.7/px}))rect.setAttribute(k,v);
  for(const [k,v] of Object.entries({x:x+(w-(window.renderPanel?0:51/px))/2,y:y+ht*0.68,'text-anchor':'middle','font-size':sz,fill:'#0b4f4b'}))txt.setAttribute(k,v);
  if(cut)rows.forEach((s,i)=>{const e=document.createElementNS(ns,'tspan');e.setAttribute('x',txt.getAttribute('x'));e.setAttribute('y',y+(i?32:16)/px);e.textContent=s;txt.append(e)});else txt.textContent=text;g.setAttribute('data-area',name);g.style.cursor='pointer';g.append(rect,txt);addAreaPencil(g,name,x+w-51/px,y,24/px);labelLayer.append(g);
 }
}
function refreshMapSelection(){
 svg.querySelectorAll('.selected-shape').forEach(e=>e.classList.remove('selected-shape'));
 if(selected)svg.querySelectorAll('[data-id]').forEach(e=>{if(e.getAttribute('data-id')===selected)e.classList.add('selected-shape')});
 $('drawingFocus').disabled=!boundsByNode.has(selected);
 window.positionNodeBar?.();window.multiPaint?.();
}

function applyView(box){
 view=box;svg.setAttribute('viewBox',[box.x,box.y,box.w,box.h].join(' '));updateAreaLabels();window.positionNodeBar?.();
}
function zoomDrawing(factor,point){
 if(!view||!world)return;
 const w=Math.min(world.w*2,Math.max(30,view.w*factor)),ratio=w/view.w;
 const p=point||{x:view.x+view.w/2,y:view.y+view.h/2};
 applyView({x:p.x-(p.x-view.x)*ratio,y:p.y-(p.y-view.y)*ratio,w,h:view.h*ratio});
}
function modelPoint(x,y){return new DOMPoint(x,y).matrixTransform(svg.getScreenCTM().inverse())}
function drawPreview(){
 const layout=layoutDrawing(data,drawingPhotos,lang),drawing=document.createDocumentFragment();
 areaDeviceIds=new Set(layout.cards.map(card=>card.n.id));
 labelObstacles=layout.segments.map(([x,y,u,v])=>({x:Math.min(x,u),r:Math.max(x,u),y:-Math.max(y,v),b:-Math.min(y,v)}));
 for(const p of layout.plants||[])labelObstacles.push({x:p.x,r:p.x+24+48*PLANT_TITLE[p.name][lang].length,y:-p.y,b:-p.y+74});
 for(const c of layout.cards)labelObstacles.push({x:c.x,r:c.x+layout.cardWidth,y:-c.y,b:-c.y+c.height});
 const previousView=view,previousChoice=$('areaJump').value;
 areaBounds=new Map();
 const areaNames=new Map(data.filter(n=>n.area).map(n=>[n.area,n]));
 for(const z of layout.zones){
  const b=areaBounds.get(z.name)||{x:Infinity,y:Infinity,r:-Infinity,b:-Infinity,en:areaNames.get(z.name)?.areaEn||z.name,sr:areaNames.get(z.name)?.areaSr};
  b.x=Math.min(b.x,z.x);b.r=Math.max(b.r,z.x+z.w);b.y=Math.min(b.y,-z.y);b.b=Math.max(b.b,-z.y+z.h);areaBounds.set(z.name,b);
 }
 const blankH=copy.blankHint?blankPlace(layout):0;
 $('areaJump').setAttribute('aria-label',t('areas'));$('areaJump').replaceChildren(option('',t('areas')));
 for(const [name,b] of areaBounds)$('areaJump').append(option(name,areaTitle(name,b.en,b.sr)));
 if(data.length)$('areaJump').append(option(NEW_AREA,t('areaAdd')));
 $('areaJump').value=areaBounds.has(previousChoice)?previousChoice:'';
 const counts=$('counts');counts.replaceChildren();
 for(const [n,k] of [[layout.cards.length,'numDevices'],[data.filter(n=>n.ip&&!n.pool).length,'numIp'],[layout.cards.reduce((sum,c)=>sum+c.pictures.length,0),'numPhoto']]){
  const part=el('span');part.append(el('b',n),document.createTextNode(t(k)));counts.append(part)
 }
 $('cableLegend').replaceChildren(...Object.keys(LINK_KEY).map(k=>{const s=el('span');s.append(cableMark(k),t(LINK_KEY[k]));return s}));
 boundsByNode.clear();
 function shape(tag,attrs,value){
  const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [name,val] of Object.entries(attrs))node.setAttribute(name,val);
  if(value!==undefined)node.textContent=value;drawing.append(node);return node;
 }
 plotDrawing(layout,{
  plantAt(p){
   const [fill,stroke]={'一车间':['#e8f3f1','#0f6b66'],'二车间':['#fdf1e3','#b45f06']}[p.name];
   shape('rect',{x:p.x,y:-p.y,width:p.w,height:p.h,rx:10,fill,stroke,'stroke-width':4});
   shape('text',{x:p.x+24,y:-p.y+62,'font-size':48,'font-weight':700,'font-family':'Segoe UI, Microsoft YaHei, sans-serif',fill:stroke},PLANT_TITLE[p.name][lang]);
  },
  frameAt(c){
   const box={x:c.x-6,y:-c.y-6,w:layout.cardWidth+12,h:c.height+12};
   boundsByNode.set(c.n.id,box);
   for(const item of c.lines)if(item.id!==c.n.id&&!boundsByNode.has(item.id))boundsByNode.set(item.id,{x:box.x,y:-c.y+item.offset-12,w:box.w,h:26});
   shape('rect',{x:c.x,y:-c.y,width:layout.cardWidth,height:c.height,rx:1,fill:'#ffffff',stroke:'#5f7c8f','vector-effect':'non-scaling-stroke','stroke-width':0.75,'data-id':c.n.id});
  },
  textAt(s,x,y,h,layer,id,region,firstLine){
   const attrs={x,y:-y,'font-size':h,'font-family':'Segoe UI, Microsoft YaHei, sans-serif',fill:layer==='TOPO_IP'?'#0f6b66':layer==='TOPO_TITLE'?'#1b2430':'#4a5766'};
   if(layer==='TOPO_TITLE')attrs['font-weight']=600;if(id)attrs['data-id']=id;
   if(region){attrs['data-edit-area']=region;attrs.class='editable-region-title';if(firstLine)attrs['data-pencil-anchor']=''}
   shape('text',attrs,s);
  },
  line(x1,y1,x2,y2,layer,k){shape('line',{x1,y1:-y1,x2,y2:-y2,stroke:k?LINK_COLOR[k]:'#b3c0cc','vector-effect':'non-scaling-stroke','stroke-width':k?2:0.68,...(k?{'data-cable':k}:{}),...(k==='pending'?{'stroke-dasharray':'6 4'}:{})})},
  imageAt(c,p,i){
   const {x,y,w,h}=drawingPhotoBox(c,p,i);shape('image',{x,y:-y-h,width:w,height:h,href:photoThumb(p.id),'data-id':p.nodeId});
  },
  dotAt(x,y,k){shape('circle',{cx:x,cy:-y,r:1.8,fill:LINK_COLOR[k]})}
 });
 if(copy.blankHint)blankDraw(shape);
 labelLayer=shape('g',{});
 svg.replaceChildren(drawing);
 world={x:-10,y:-17,w:layout.xmax+20,h:-layout.ymin+27+blankH};
 applyView(previousView&&(drawnData===data||drawnLang===lang)?previousView:world);
 drawnData=data;drawnLang=lang;refreshMapSelection();
}
Object.assign(copy,{
 "cable":["到上联设备的线缆","Cable to uplink","Kabl do nadređenog"],"cableCopper":["网线","Copper","Bakar"],"cableFiber":["光纤","Fiber","Optika"],"cablePending":["待核实","To verify","Za proveru"],"cableDone":["线缆类型已修改","Cable type changed","Tip kabla je promenjen"],
 "plantLabel":["所属车间","Workshop","Pogon"],"plantPick":["请选择","Choose","Izaberite"],
 "plant1":["一车间","Workshop 1","Pogon 1"],"plant2":["二车间","Workshop 2","Pogon 2"],"plant0":["不归车间","No workshop","Bez pogona"],
 "plantHint":["决定这个区域排在哪个车间的框里，和区域名无关，不改设备的上联。","Sets which workshop frame the area is drawn in. Independent of the area name; uplinks stay the same.","Određuje u kom okviru pogona se oblast crta. Ne zavisi od naziva; veze ostaju iste."],
 "plantAsk":["请选择所属车间","Choose the workshop","Izaberite pogon"],
 "rowLabel":["排在哪一排","Row","Red"],"rowMain":["主流程（中间一排）","Main process (middle row)","Glavni proces (srednji red)"],"rowAux":["辅助区域（最下面一排）","Auxiliary (bottom row)","Pomoćna oblast (donji red)"],
 "rowHint":["碎矿、浮选、脱水这类选主流程；水处理、机电车间这类选辅助区域。","Main process: crushing, flotation, dewatering. Auxiliary: water treatment, maintenance.","Glavni proces: drobljenje, flotacija, odvodnjavanje. Pomoćna oblast: obrada vode, održavanje."]
});
const PLANT_KEY={'一车间':'plant1','二车间':'plant2',[PLANT_NONE]:'plant0'};
function plantSelect(select){
 for(const [value,key] of [['','plantPick'],...Object.entries(PLANT_KEY)]){const o=new Option(t(key),value);o.dataset.t=key;select.append(o)}
 return select;
}
const ROW_KEY={[ROW_MAIN]:'rowMain',[ROW_AUX]:'rowAux'};
function rowSelect(select){
 for(const [value,key] of Object.entries(ROW_KEY)){const o=new Option(t(key),value);o.dataset.t=key;select.append(o)}
 select.value=ROW_AUX;return select;
}
for(const id of ['regionRow','inlineRow'])rowSelect($(id));
// 新建时，名称以“一车间”“二车间”开头就先替用户选好
const plantGuess=(name,select)=>{if(!select.value)select.value=plantByName(name.value.trim())};
for(const [name,select] of [['regionZh','regionPlant'],['inlineZh','inlinePlant']]){plantSelect($(select));$(name).addEventListener('input',()=>plantGuess($(name),$(select)))}
let editingRegion=null,initialRegionFields='';
const regionFields=()=>['regionZh','regionEn','regionSr'].map(id=>$(id).value.trim());
function setRegionMode(name){
 editingRegion=name;$('moveRegion').hidden=!name||blankIsEmpty(name);
 const creating=name===null;
 $('areaAnchorControls').hidden=!creating;
 $('dissolveArea').hidden=creating;
 const title=$('regionTitle');
 title.dataset.t=creating?'areaCreateTitle':'areaSettings';
 title.textContent=t(title.dataset.t);
}
function regionRevision(){
 return JSON.stringify([regionFields(),$('regionPlant').value,$('regionRow').value,regionNames.snapshot(),editingRegion===null?$('areaAnchor').value:'']);
}
function areaScope(id){
 const {map,groups}=indexes(),ids=new Set();
 if(!areaDeviceIds.has(id))return ids;
 const previous=path(id,map).reverse().find(n=>n.area||n.areaStop)?.area||'';
 const visit=n=>{
  if(n.id!==id&&n.area&&n.area!==previous)return;
  ids.add(n.id);
  for(const child of groups.get(n.id)||[])visit(child);
 };
 visit(map.get(id));return ids;
}
function showAreaScope(){
 const ids=areaScope($('areaAnchor').value);
 const devices=data.filter(n=>ids.has(n.id)&&areaDeviceIds.has(n.id)).length;
 const cameras=data.filter(n=>ids.has(n.id)&&n.ip).length;
 $('areaScope').textContent=ids.size?t('areaScope').replace('{d}',devices).replace('{c}',cameras):t(normalize($('areaAnchorFilter').value)&&$('areaAnchor').options.length<2?'areaPickDevice':'blankScope');
 $('regionError').textContent='';
}
function filterAreaDevices(preferred){
 const query=fzTokens($('areaAnchorFilter').value).length;
 const options=fzRank(data.filter(n=>areaDeviceIds.has(n.id)),n=>[n.code,label(n),n.name,n.en,n.sr,n.ip],$('areaAnchorFilter').value).map(r=>r.it);
 const select=$('areaAnchor');
 select.replaceChildren(...options.map(n=>new Option(relationLabel(n),n.id)));
 if(!options.length)select.add(new Option(t('areaNoDevice'),''));
 else{select.prepend(new Option(t('blankPick'),''));select.value=!query?'':options.some(n=>n.id===preferred)?preferred:options[0].id}
 showAreaScope();
}
$('areaAnchorFilter').oninput=()=>filterAreaDevices($('areaAnchor').value);
$('areaAnchor').onchange=showAreaScope;
$('addRegion').onclick=()=>{
 if(projectWriting||photoBusy)return;
 setRegionMode(null);
 for(const id of ['regionZh','regionEn','regionSr','areaAnchorFilter'])$(id).value='';
 filterAreaDevices('');regionNames.start();$('regionPlant').value='';$('regionRow').value=ROW_AUX;
 initialRegionFields=regionRevision();
 clearToast();$('regionDialog').showModal();$('regionZh').focus();
};
function openRegionFromMap(name){
 if(projectWriting||photoBusy||window.mbGuard())return;

 const region=data.find(n=>n.area===name);
 if(!region)return;
 $('areaJump').value=name;setRegionMode(name);
 $('regionZh').value=name;$('regionEn').value=region.areaEn||'';
 $('regionSr').value=region.areaSr||'';$('regionPlant').value=areaPlant(name);$('regionRow').value=areaRow(name);
 regionNames.start(region.areaReview);initialRegionFields=regionRevision();
 $('regionError').textContent='';clearToast();$('regionDialog').showModal();const input=$(['regionZh','regionEn','regionSr'][lang]);input.focus();input.select();
}
$('dissolveArea').onclick=()=>{
 if(!editingRegion||!$('regionDialog').open||projectWriting||photoBusy)return;
 const {map}=indexes(),name=editingRegion,display=parentAreaTitle(name);
 const affected=data.filter(n=>!n.areaSlot&&path(n.id,map).reverse().find(item=>item.area||item.areaStop)?.area===name).length;
 if(!window.confirm(!affected?t('blankRemove').replace('{name}',()=>display):t('confirmDissolve').replace('{count}',String(affected)).replace('{name}',()=>display)))return;
 const updated=data.filter(node=>!(node.areaSlot&&node.area===name)).map(node=>{
  if(node.area!==name)return node;
  const {area,areaEn,areaSr,areaReview,areaPlant,areaRow,...remaining}=node;
  return remaining;
 });
 if(!save(updated,'areaRemoved')){$('regionError').textContent=t(status);return}
 $('regionDialog').close();editingRegion=null;render();
 notifyAction(true,'areaRemoved',display);
};
$('regionCancel').onclick=()=>$('regionDialog').close();
$('regionForm').onsubmit=e=>{
 e.preventDefault();
 const [zh,en,sr]=regionFields();
 const error=$('regionError');
 if(!zh){error.textContent=t('areaRequired');$('regionZh').focus();return}
 if(regionRevision()===initialRegionFields){$('regionDialog').close();notifyAction(null,'unchanged');return}
 if(data.some(n=>n.area&&n.area!==editingRegion&&normalize(n.area)===normalize(zh))){error.textContent=t('areaNameTaken');$('regionZh').focus();return}
 const creating=editingRegion===null,anchor=$('areaAnchor').value;
 const blank=creating&&!anchor&&$('areaAnchor').options.length>1;
 const ids=creating?areaScope(anchor):null;
 if(creating&&!blank&&!ids.size){error.textContent=t('areaPickDevice');$('areaAnchorFilter').focus();return}
 const plant=$('regionPlant').value;if(!plant){error.textContent=t('plantAsk');$('regionPlant').focus();return}
 const row=$('regionRow').value;
 const updated=blank?[...data,blankNode([zh,en,sr])]:data.map(n=>{
  const included=creating?ids.has(n.id)&&(n.id===anchor||n.area):n.area===editingRegion;
  return included?{...n,area:zh,areaEn:en,areaSr:sr,areaReview:regionNames.state(),areaPlant:plant,areaRow:row,...(n.areaSlot?{name:zh,en}:{})}:n;
 });
 // 换车间、换排会重排整张图：先在图上预览，点“应用”才保存
 const moved=creating?[]:[plant!==areaPlant(editingRegion)&&t('plantLabel')+' '+t(PLANT_KEY[plant]),row!==areaRow(editingRegion)&&t('rowLabel')+' '+t(ROW_KEY[row])].filter(Boolean);
 if(moved.length&&areaDevices(editingRegion)){$('regionDialog').close();areaPreview(updated,editingRegion,zh,areaTitle(zh,en,sr)+'：'+moved.join('，'));return}
 const message=blank?'blankCreated':creating?'areaCreated':'areaRenamed';
 if(!save(updated,message)){error.textContent=t(status);return}
 $('regionDialog').close();render();$('areaJump').value=zh;frameArea(zh);if(blank)selectArea(zh);$('areaJump').value=zh;notifyAction(true,message,areaTitle(zh,en,sr));
};
$('areaJump').onchange=()=>{
 const picker=$('areaJump');
 if(moveSession?.picking&&picker.value&&picker.value!==NEW_AREA){returnMoveMap(null,picker.value);return}
 if(picker.value===NEW_AREA){picker.value='';$('addRegion').click();return}
 if(picker.value){frameArea(picker.value);notifyAction(true,'areaLocated',picker.selectedOptions[0].text)}
 else{applyView(world);notifyAction(true,'fullView')}
};
$('previewDrawing').onclick=()=>{
 $('drawingDialog').append($('drawingPanel'));$('drawingClose').hidden=false;$('previewDrawing').hidden=true;
 $('drawingDialog').showModal();$('below').hidden=false;updateAreaLabels();notifyAction(true,'previewOpen');
};
$('drawingClose').onclick=()=>{$('drawingDialog').close();notifyAction(true,'previewClosed')};
$('drawingDialog').onclose=()=>{$('below').hidden=true;$('boardDock').append($('drawingPanel'));$('previewDrawing').hidden=false;$('drawingClose').hidden=true;updateAreaLabels()};
new ResizeObserver(()=>updateAreaLabels()).observe(svg);
function zoomFromButton(factor){
 zoomDrawing(factor);notifyAction(true,'zoomLevel',Math.round(100*world.w/view.w)+'%');
}
$('drawingMinus').onclick=()=>zoomFromButton(1.5);$('drawingPlus').onclick=()=>zoomFromButton(1/1.5);
$('drawingFit').onclick=()=>{applyView(world);notifyAction(true,'fullView')};
$('drawingFocus').onclick=()=>{if(boundsByNode.has(selected)){applyView(boundsByNode.get(selected));notifyAction(true,'nodeSelected',label(indexes().map.get(selected)))}};
svg.addEventListener('wheel',e=>{e.preventDefault();zoomDrawing(e.deltaY>0?1.2:1/1.2,modelPoint(e.clientX,e.clientY))},{passive:false});
svg.onpointerdown=e=>{
 if(!e.isPrimary||e.button!==0)return;
 drag={id:e.pointerId,box:view,clientX:e.clientX,clientY:e.clientY,target:e.target.getAttribute('data-id')||window.hitCard?.(e.clientX,e.clientY),addArea:e.target.closest('[data-add-area]')?.getAttribute('data-add-area'),editArea:e.target.closest('[data-add-area]')?null:e.target.closest('[data-edit-area]')?.getAttribute('data-edit-area'),area:e.target.closest('[data-area]')?.getAttribute('data-area'),inv:svg.getScreenCTM().inverse(),moved:false};
 svg.setPointerCapture(e.pointerId);
};
svg.onpointermove=e=>{
 if(!drag||e.pointerId!==drag.id)return;
 const dx=e.clientX-drag.clientX,dy=e.clientY-drag.clientY;
 if(Math.hypot(dx,dy)<3&&!drag.moved)return;
 drag.moved=true;
 applyView({...drag.box,x:drag.box.x-dx*drag.inv.a,y:drag.box.y-dy*drag.inv.d});
};
svg.onpointerup=e=>{
 if(!drag||e.pointerId!==drag.id)return;
 const moved=drag.moved,target=moved?null:drag.target,area=drag.moved?null:drag.area,editArea=drag.moved?null:drag.editArea,addArea=drag.moved?null:drag.addArea;drag=null;window.positionNodeBar?.();
 if(addArea&&!moveSession){addDeviceToArea(addArea);return}
 if((editArea||area||target)&&returnMoveMap(target,editArea||area))return;
 if(editArea){openRegionFromMap(editArea);return}
 if(area){$('areaJump').value=area;$('areaJump').onchange();return}
 if(target&&(e.ctrlKey||e.metaKey)&&window.multiToggle){multiToggle(target);return}
 if(target){window.multiClearOnClick?.();selected=target;render();notifyAction(true,'nodeSelected',label(indexes().map.get(target)))}
 else if(!moved&&!e.ctrlKey&&!e.metaKey&&!moveSession?.picking)window.closePanel?.();
};
svg.onpointercancel=()=>{drag=null;window.positionNodeBar?.()};
svg.addEventListener('keydown',e=>{
 const control=e.target.closest('.area-pencil');
 if(control&&(e.key==='Enter'||e.key===' ')){
  e.preventDefault();const area=control.getAttribute('data-edit-area');if(!returnMoveMap(null,area))openRegionFromMap(area);
 }
});

window.addEventListener('pageshow',e=>{if(e.persisted){undoSteps.length=0;render()}});
window.addEventListener('beforeunload',e=>{if(!HOST.reloading&&(projectDirty()||formDirty()||($('regionDialog').open&&regionRevision()!==initialRegionFields)||photoBusy||projectWriting)){e.preventDefault();e.returnValue=''}});

document.addEventListener('keydown',e=>{
 if(!(e.ctrlKey||e.metaKey)||e.altKey)return;
 const k=e.key.toLowerCase();
 if(k==='s'&&($('moveDialog').open||moveSession?.picking)){e.preventDefault();return}
 if(k==='s'){
  e.preventDefault();
  if(e.repeat||projectWriting||photoBusy)return;
  if($('regionDialog').open){$('regionForm').requestSubmit();if($('regionDialog').open)return}
  if($('dialog').open){
   $('editor').requestSubmit();
   if($('dialog').open)return;
  }
  void confirmProject();
  return;
 }
 if(k==='z'&&!e.shiftKey&&!document.querySelector('dialog[open]')&&!e.target.closest('input,textarea,select,[contenteditable="true"]')){
  e.preventDefault();undoChange();
 }
});
const languageCodes=['zh','en','sr'];
const languageNames=['中文','English','Srpski'];
function localNames(value,source,area,fieldKey){
 const rows=area?data.filter(n=>n.area).map(n=>[n.area,n.areaEn,n.areaSr]):
  fieldKey!=='name'?data.filter(n=>n[fieldKey]?.values).map(n=>n[fieldKey].values):data.filter(n=>n.code||n.nameReview).map(n=>[n.name,n.en,n.sr]);
 const norm=v=>String(v||'').trim().replace(/\s+/g,' ').toLocaleLowerCase().normalize('NFC');
 const input=norm(source===2?latinSerbian(value):value),merged=['','',''];
 for(const row of rows){
  const key=norm(row[source]);if(!key)continue;
  if(key===input){for(let i=0;i<3;i++)merged[i]||=row[i]||''}
 }
 // Reuse number patterns only when the same single number appears in all three names.
 const parts=value.match(/\d+/g);
 if(parts?.length===1){
  for(const row of rows){
   if(row.some(v=>!v))continue;
   const template=row.every(v=>v.includes('#')&&!/\d/.test(v));
   const original=row[source].match(/\d+/g);
   if(!template&&(!original||original.length!==1||row.some(v=>v.match(/\d+/g)?.join('|')!==original[0])))continue;
   const tokens=row.map(v=>template?v:v.replace(/\d+/,'#'));
   if(norm(tokens[source])!==input.replace(/\d+/,'#'))continue;
   tokens.forEach((v,i)=>merged[i]||=v.replace('#',parts[0]));break;
  }
 }
 return merged;
}
function latinSerbian(value){
 const cy='абвгдђежзијклљмнњопрстћуфхцчџш',lat=['a','b','v','g','d','đ','e','ž','z','i','j','k','l','lj','m','n','nj','o','p','r','s','t','ć','u','f','h','c','č','dž','š'];
 return value.replace(/[А-Ша-шЂђЈјЉљЊњЋћЏџ]/g,ch=>{const i=cy.indexOf(ch.toLowerCase());if(i<0)return ch;const s=lat[i];return ch===ch.toLowerCase()?s:s[0].toUpperCase()+s.slice(1)});
}
function translationEditor(hostId,ids,isArea,fieldKey='name'){
 const host=$(hostId),fields=ids.map($);host.className='translation-tools';
 let infer=false,source=0,locks=[false,false,false],proposals=['','',''],epoch=0,timer=0,busy=false,dirty=false,dirtySource=false,basis='',note='';
 const picker=el('select'),statusLine=el('p'),controls=el('div'),review=el('div'),settings=el('details');
 const pickerLabel=el('label'),heading=el('summary');
 pickerLabel.append(picker);settings.append(heading,pickerLabel,controls,review);
 host.replaceChildren(statusLine,settings);
 function state(){return {source,reviewed:[...locks],suggestions:[...proposals],basis}}
 function draw(){
  picker.replaceChildren(...languageNames.map((n,i)=>option(String(i),n)));picker.value=String(source);
  pickerLabel.firstChild===picker&&pickerLabel.prepend(document.createTextNode(''));
  pickerLabel.firstChild.textContent=t('sourceLang')+' ';
  heading.textContent=t('sync');statusLine.textContent=busy?t('waitTranslate'):note?t(note):'';
  controls.replaceChildren(button(t('retry'),()=>{dirtySource=true;void perform()}));
  review.replaceChildren();
  fields.forEach((f,i)=>{
   if(i===source)return;
   const line=el('div'),check=el('input'),caption=el('label');check.type='checkbox';check.checked=locks[i];check.disabled=!f.value.trim();
   caption.append(check,document.createTextNode(languageNames[i]+' · '+t(locks[i]?'reviewed':'pending')));
   check.onchange=()=>{locks[i]=check.checked;dirty=true;draw()};line.append(caption);
   if(proposals[i]&&proposals[i]!==f.value){line.append(button(t('accept')+' · '+proposals[i],()=>{f.value=proposals[i];proposals[i]='';locks[i]=true;dirty=true;draw()},'proposal'))}
   review.append(line);
  });
 }
 function start(saved){
  clearTimeout(timer);epoch++;busy=dirty=dirtySource=false;note='';source=saved?.source??lang;
  infer=!fields.some(f=>f.value.trim());
  locks=fields.map((f,i)=>saved?.reviewed?.[i]??Boolean(f.value.trim()));
  proposals=fields.map((f,i)=>saved?.suggestions?.[i]||'');basis=saved?.basis||fields[source].value.trim();draw();
 }
 const isCode=v=>isArea&&/^[A-Z][A-Z0-9 .#&\/-]{0,11}$/.test(v); // BFS 这类缩写当区域名：三种语言写一样的，不猜成英文
 async function perform(){
  clearTimeout(timer);const token=++epoch;
  if(infer&&fields.filter(f=>f.value.trim()).length===1){
   const raw=fields[source].value.trim();
   let detected=source;
   if(isCode(raw)){}
   else if(/[\u3400-\u9fff]/.test(raw))detected=0;
   else if(/[А-Яа-яЂђЈјЉљЊњЋћЏџčćžšđ]/iu.test(raw))detected=2;
   else if(/[a-z]/i.test(raw)){
    const matches=languageCodes.map((_,i)=>localNames(raw,i,isArea,fieldKey).some(Boolean));
    if(matches.filter(Boolean).length===1)detected=matches.indexOf(true);
    else if(/\b(svic|orman|ulaz|izlaz|magacin|kamera|pogon|prostorija|stanica|kod|ispod|sprat)\b/i.test(raw))detected=2;
    else if(source===0)detected=1;
   }
   if(source!==detected&&raw){fields[source].value='';source=detected;fields[source].value=raw;if(fields.includes(document.activeElement))fields[source].focus()}
  }
  const from=source,value=fields[from].value.trim();
  proposals=['','',''];note='';busy=!!value;basis=value;draw();
  if(!value){busy=false;dirtySource=false;draw();return}
  const local=localNames(value,from,isArea,fieldKey);let remote; // 图里没有同名的，才用系统的术语表和翻译接口问一次
  await Promise.all(fields.map(async(field,i)=>{
   if(i===from)return;
   let result=local[i]||(isCode(value)?value:''), problem='';
   if(!result)try{result=(await(remote??=HOST.translate(value)))[i]||''}catch{problem='failed'}
   if(token!==epoch)return;
   if(result){if(locks[i])proposals[i]=result===field.value?'':result;else field.value=result}
   else{if(!locks[i])field.value='';note=problem}
  }));
  if(token===epoch){busy=dirtySource=false;draw()}
 }
 fields.forEach((field,i)=>field.addEventListener('input',()=>{
  const emptyOthers=fields.every((f,j)=>i===j||!f.value.trim());
  if(emptyOthers||!fields[source].value.trim())source=i;
  dirty=true;
  if(i===source){dirtySource=true;epoch++;busy=false;clearTimeout(timer);timer=setTimeout(perform,900)}
  else{locks[i]=!!field.value.trim();proposals[i]=''}
  draw();
 }));
 picker.onchange=()=>{infer=false;source=Number(picker.value);dirty=dirtySource=true;void perform()};
 return {start,state,get changed(){return dirty},snapshot:()=>JSON.stringify(state()),get pending(){return busy||dirtySource},finish:perform};
}
const deviceNames=translationEditor('deviceLang',['fullName','foreignTitle','srTitle'],false);
const extraFields=['locationText','noteText'].map(key=>{
 const group=el('fieldset'),legend=el('legend');legend.dataset.t=key;group.append(legend);
 const ids=languageCodes.map((code,i)=>{
  const caption=el('label',languageNames[i]),input=el('input');input.id=key+code;caption.append(input);group.append(caption);return input.id;
 });
 const host=el('section');host.id=key+'Sync';group.append(host);$('extraInput').append(group);
 const tr=translationEditor(host.id,ids,false,key);
 const values=()=>ids.map(id=>$(id).value.trim());
 return {key,tr,start(n){ids.forEach((id,i)=>$(id).value=n?.[key]?.values?.[i]||'');tr.start(n?.[key]?.review)},
 value(){const v=values();return v.some(Boolean)?{values:v,review:tr.state()}:null},snapshot(){return JSON.stringify([values(),tr.state()])}};
});
const inlineNames=translationEditor('inlineLang',['inlineZh','inlineEn','inlineSr'],true);
const regionNames=translationEditor('regionLang',['regionZh','regionEn','regionSr'],true);
$('regionZh').required=false;
for(const form of [$('editor'),$('regionForm')]){
 let committing=false;
 form.addEventListener('submit',async e=>{
  const session=bundle, editorToken=form=== $('editor')?editorStart:initialRegionFields;
  const translators=form===$('editor')?[deviceNames,...extraFields.map(f=>f.tr),...(bundle?.rows||[]).map(r=>r.translator).filter(Boolean),...(bundle&&$('deviceArea').value===NEW_AREA?[inlineNames]:[])]:[regionNames];
  if(!translators.some(t=>t.pending)&&!committing)return;
  e.preventDefault();e.stopImmediatePropagation();if(committing)return;
  committing=true;
  try{while(translators.some(t=>t.pending)&&form.closest('dialog').open)await Promise.all(translators.filter(t=>t.pending).map(t=>t.finish()))}
  finally{committing=false}
  await new Promise(resolve=>setTimeout(resolve,0));
  if(form.closest('dialog').open&&session===bundle&&editorToken===(form===$('editor')?editorStart:initialRegionFields))form.requestSubmit();
 },true);
}

let moveSession=null;
function moveTextArea(owner){return owner?areaTitle(owner.area,owner.areaEn,owner.areaSr):t('ungroupedMove')}
function startMove(id,region=''){
 if(projectWriting||photoBusy||!id&&!region)return;
 if($('regionDialog').open)$('regionDialog').close();
 const ix=moveIndex(data),dev=ix.map.get(id);moveSession={base:data,id,region,picking:false,edges:region?regionalEdges(ix,region):[]};
 $('moveSource').textContent=region?moveTextArea(data.find(n=>n.area===region)):relationLabel(dev);
 $('moveMode').value='follow';$('moveScope').value='branch';$('moveModeBox').hidden=$('moveScopeBox').hidden=!!region;
 $('moveArea').replaceChildren(option('',t('allMoveAreas')));
 for(const [area,n] of new Map(data.filter(n=>n.area).map(n=>[n.area,n])))$('moveArea').append(option(area,moveTextArea(n)));
 $('moveLeft').replaceChildren(option('?',t('chooseLeft')),option('',t('none')));
 if(dev)for(const n of data.filter(x=>x.code&&!branch(id,ix.groups).has(x.id)))$('moveLeft').append(option(n.id,relationLabel(n)));
 $('moveEdges').replaceChildren();$('moveEdgesBox').hidden=!region;
 for(const {n,entry} of moveSession.edges){
  const box=el('label'),check=el('input');check.type='checkbox';check.value=n.id;check.checked=entry;
  const p=ix.map.get(n.parent);box.append(check,document.createTextNode((p?.code||p?.name||t('none'))+' → '+n.code));$('moveEdges').append(box);
 }
 $('moveSearch').value='';fillMoveTargets('?');$('moveDialog').showModal();refreshMovePreview();
}
function fillMoveTargets(preferred){
 const m=moveSession;if(!m)return;const sel=$('moveTarget'),ix=moveIndex(data),q=fzTokens($('moveSearch').value);
 const old=preferred??sel.value,area=$('moveArea').value;sel.replaceChildren(option('?',t('chooseMoveTarget')));
 if(area)sel.append(option('',t('none')));
 for(const {it:n} of fzRank(data.filter(n=>n.code&&(!area||ix.area(n.id)?.area===area)),n=>[n.code,label(n),n.name,n.en,n.sr],q))sel.append(option(n.id,relationLabel(n)));
 sel.value=[...sel.options].some(o=>o.value===old)?old:'?';
 if(q.length&&sel.value==='?'&&[...sel.options].filter(o=>o.value&&o.value!=='?').length===1)sel.value=sel.options[sel.options.length-1].value;
 fillMoveOrder();
}
function fillMoveOrder(){
 const sel=$('moveOrder'),target=$('moveTarget').value;sel.replaceChildren(option('',t('last')));
 if(target&&target!=='?')for(const n of data.filter(n=>n.parent===target&&n.code&&n.id!==moveSession.id))sel.append(option(n.id,t('before')+' '+n.code));
}
function miniMap(layout,focusIds,targets,crossings){
 const svg=$('movePreview');svg.replaceChildren();const ns='http://www.w3.org/2000/svg',w=layout.cardWidth;
 function shape(tag,attrs,val){const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(val)e.textContent=val;svg.append(e);return e}
 const focus=layout.cards.filter(c=>focusIds.has(c.n.id)||targets.has(c.n.id));
 if(!focus.length)return;
 const left=Math.min(...focus.map(c=>c.x))-30,right=Math.max(...focus.map(c=>c.x+w))+30,
 top=Math.min(...focus.map(c=>-c.y))-40,bottom=Math.max(...focus.map(c=>-c.y+c.height))+35;
 svg.setAttribute('viewBox',[left,top,right-left,bottom-top].join(' '));
 for(const z of layout.zones)shape('rect',{x:z.x,y:-z.y,width:z.w,height:z.h,fill:'none',stroke:'#b6c2ce'});
 for(const [x,y,u,v] of layout.segments){const active=focus.some(c=>(c.x+w/2===u&&c.y===v)||(c.x+w===x&&c.y-8===y));shape('line',{x1:x,y1:-y,x2:u,y2:-v,stroke:active?'#ff8c1a':'#7fa9a6','stroke-width':active?3:1.5})}
 for(const c of layout.cards){if(c.x>right||c.x+w<left||-c.y>bottom||-c.y+c.height<top)continue;
  const col=focusIds.has(c.n.id)?'#ff8c1a':targets.has(c.n.id)?'#0f6b66':'#9fb1c1';
  shape('rect',{x:c.x,y:-c.y,width:w,height:c.height,rx:3,stroke:col,fill:'#ffffff','stroke-width':3});
  shape('text',{x:c.x+8,y:-c.y+Math.min(18,c.height-2),fill:col,'font-size':14},c.n.code||c.n.name);
 }
 for(const [x,y] of crossings)shape('circle',{cx:x,cy:-y,r:5,stroke:'#c4352b','stroke-width':2,fill:'none'});
}
function refreshMovePreview(){
 const m=moveSession;if(!m)return;m.plan=null;$('moveApply').disabled=true;$('moveChanges').replaceChildren();$('movePreview').replaceChildren();
 const ix=moveIndex(data),target=$('moveTarget').value,single=$('moveScope').value==='single'&&!m.region;
 const needsLeft=single&&moveMembers(ix,m.id,true).detached.length>0;$('moveLeftBox').hidden=!needsLeft;
 const left=$('moveLeft').value,area=$('moveArea').value;
 $('moveMode').disabled=!target;if(!target)$('moveMode').value='follow';
 if(m.base!==data){$('moveStatus').textContent=t('deviceChanged');return}
 if(target==='?'||(!target&&!area)){$('moveStatus').textContent=t('chooseMoveTarget');return}
 try{
  const plan=movePlan(data,{id:m.id,region:m.region,parent:target||null,destRegion:target?null:area,keep:$('moveMode').value==='keep',single,left:needsLeft&&left==='?'?undefined:left||null,before:$('moveOrder').value,edges:[...$('moveEdges').querySelectorAll(':checked')].map(e=>e.value)});
  const after=moveIndex(plan.next),affected=new Set([...plan.moving,...plan.edits.keys()].filter(id=>ix.map.get(id)?.code));
  const list=$('moveChanges');
  for(const id of affected){
   const a=ix.map.get(id),b=after.map.get(id),oldArea=moveTextArea(ix.area(id)),newArea=moveTextArea(after.area(id));
   const oldP=ix.map.get(a.parent),newP=after.map.get(b.parent);
   const li=el('li',a.code+' · '+oldArea+(oldArea!==newArea?' → '+newArea:'')+' · '+t('uplinkPick')+' '+(oldP?.code||oldP?.name||t('none'))+(a.parent!==b.parent?' → '+(newP?.code||newP?.name||t('none')):''));list.append(li);
  }
  const layout=layoutDrawing(plan.next,drawingPhotos,lang),cross=wireCrossings(layout.segments);
  miniMap(layout,new Set(plan.roots),new Set(target?[target]:[]),cross);
  $('moveStatus').textContent=t('moveAffected')+' '+affected.size+'　·　'+t('moveCrossings')+' '+cross.length;
  $('moveApply').disabled=false;m.plan=plan;
 }catch(err){$('moveStatus').textContent=copy[err.message]?t(err.message):err.message}
}
function pickMoveMap(){
 const m=moveSession;if(!m)return;m.picking=true;$('moveDialog').close();$('moveBar').hidden=false;
 $('moveBar').scrollIntoView({block:'center'});applyView(world);
}
function returnMoveMap(id,region){
 const m=moveSession;if(!m?.picking)return false;m.picking=false;$('moveBar').hidden=true;
 const ix=moveIndex(data),dev=path(id,ix.map).reverse().find(n=>n.code);
 if(dev||region){$('moveArea').value=region||'';$('moveSearch').value='';fillMoveTargets(dev?.id||'?')}
 $('moveDialog').showModal();refreshMovePreview();return true;
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&moveSession?.picking){e.preventDefault();returnMoveMap()}});
function stopMove(){moveSession=null;$('moveBar').hidden=true;if($('moveDialog').open)$('moveDialog').close()}
$('moveDevice').onclick=()=>{const d=selectedDevice();if(d)startMove(d.id)};
$('moveRegion').onclick=()=>{if(editingRegion)startMove(null,editingRegion)};
$('moveSearch').oninput=()=>{fillMoveTargets();refreshMovePreview()};
$('moveArea').onchange=()=>{$('moveSearch').value='';fillMoveTargets('?');refreshMovePreview()};
$('moveTarget').onchange=()=>{fillMoveOrder();refreshMovePreview()};
for(const id of ['moveMode','moveScope','moveOrder','moveEdges','moveLeft'])$(id).onchange=refreshMovePreview;
$('moveMapPick').onclick=pickMoveMap;$('moveReturn').onclick=()=>returnMoveMap();$('moveCancel').onclick=stopMove;
$('moveDialog').addEventListener('cancel',()=>{moveSession=null;$('moveBar').hidden=true});
$('moveApply').onclick=async()=>{
 const m=moveSession;if(!m?.plan||m.saving)return;
 m.saving=true;const apply=()=>{if(m.base!==data||localStorage.getItem(key)!==savedRevision){$('moveStatus').textContent=t('deviceChanged');return false}return save(m.plan.next,'saved')};
 try{
  if(!(navigator.locks?await navigator.locks.request(key+'.device-save',apply):apply())){if(status==='storage')$('moveStatus').textContent=t(status);return}
  const id=m.id||m.plan.roots[0];stopMove();locate(id,true);notifyAction(true,'saved');
 }finally{m.saving=false}
};

if(projectDirty())scheduleAutoSave(1500);


// ===== 方案 A：地图只负责查看和点选；所有增、删、改集中在右侧编辑面板（2026-12-16） =====
// 清掉旧版本存档时误存进 HTML 的界面元素（stale UI）
document.querySelectorAll('#nodeBar,#inlineIp,#ctxMenu,#inlineName,#pnlBar,#pnlMenu,.pnl-hint,#multiBox,#mbBanner,#lsTabs,#listPanel,#dndTip,#dndLayer').forEach(e=>e.remove());
if(!copy.saveFailed)copy.saveFailed=['保存失败','Save failed','Čuvanje nije uspelo'];
Object.assign(copy,{
 "ioMenu":["导入 / 导出 ▾","Import / export ▾","Uvoz / izvoz ▾"],
 "saveHtml":["下载 HTML","Download HTML","Preuzmi HTML"],
 "htmlSaved":["已下载离线查看版","Offline copy downloaded","Verzija za pregled bez mreže je preuzeta"],
 "ioHtml":["离线查看版，一个文件，双击用 Chrome 打开就能看全部设备、IP 和照片，只能看不能改","Offline copy in one file: double-click to open it in Chrome and see all devices, IPs and photos. View only","Jedna datoteka za pregled bez mreže: otvorite je u Chrome-u i vidite sve uređaje, IP adrese i fotografije. Samo pregled"],
 "ioCad":["ZIP（图纸 + 照片），看图、打印。先解压，再用中望 CAD 或 AutoCAD 打开 .dxf","ZIP (drawing + photos) for viewing and printing. Extract it first, then open the .dxf in ZWCAD or AutoCAD","ZIP (crtež + fotografije) za pregled i štampu. Prvo raspakujte, pa otvorite .dxf u programu ZWCAD ili AutoCAD"],
 "ioXlOut":["IP 清单（.xlsx），用 Excel 或 WPS 查看、修改","IP list (.xlsx), view and edit in Excel or WPS","Spisak IP adresa (.xlsx), pregled i izmena u programu Excel ili WPS"],
 "ioXlIn":["用改好的清单更新 IP 资料，先看差异再写入","Update the IP details from an edited list; you see the differences first","Ažurira IP podatke iz izmenjenog spiska; prvo se prikazuju razlike"],
 "ioOut":["整套数据和照片（.json），用来备份或搬到另一套系统，不用打开看","All data and photos (.json) for backup or moving to another system; not meant to be opened","Svi podaci i fotografije (.json) za rezervnu kopiju ili prenos u drugi sistem; ne otvara se ručno"],
 "ioIn":["注意：会替换整张图。选「导出数据」或「下载 HTML」得到的文件，或原来的单机版 HTML","Careful: this replaces the whole map. Pick a file from “Export data” or “Download HTML”, or the old stand-alone HTML","Pažnja: zamenjuje celu šemu. Izaberite datoteku iz „Izvezi podatke“ ili „Preuzmi HTML“, ili stari samostalni HTML"],
 "addMenu":["＋ 新增 ▾","＋ Add ▾","＋ Dodaj ▾"],
 "addArea":["＋ 区域","＋ Area","＋ Oblast"],
 "addDev":["＋ 设备（交换机 / 机柜）","＋ Device (switch / cabinet)","＋ Uređaj (svič / orman)"],
 "addCam":["＋ 摄像头 IP","＋ Camera IP","＋ IP kamere"],
 "actMove":["⇄ 移动","⇄ Move","⇄ Premesti"],
 "actDelete":["删除","Delete","Obriši"],
 "pnlSelDev":["当前选中 · 设备","Selected · device","Izabrano · uređaj"],
 "pnlSelNode":["当前选中","Selected","Izabrano"],
 "pnlName":["名称（直接改，离开输入框自动保存）","Name (edit directly, saved when you leave the box)","Naziv (menja se direktno, čuva se kad napustite polje)"],
 "pnlArea":["所在区域","Area","Oblast"],
 "pnlUp":["上联设备","Uplink device","Nadređeni uređaj"],
 "pnlAreaEdit":["✎ 区域设置","✎ Area settings","✎ Podešavanja oblasti"],
 "pnlMoreEdit":["更多字段…","More fields…","Još polja…"],
 "pnlIps":["摄像头 IP（{n} 个）","Camera IPs ({n})","IP kamere ({n})"],
 "pnlAddRow":["＋ 添加一行 IP","＋ Add IP row","＋ Dodaj red IP"],
 "pnlDelRow":["删除这个 IP","Delete this IP","Obriši ovu IP adresu"],
 "pnlNoDev":["这个节点不属于任何设备，不能直接加 IP。","This node has no device above it, so IPs cannot be added here.","Ovaj čvor nema nadređeni uređaj, pa se IP ne može dodati."],
 "pickDeviceFirst":["请先点选一台设备，再添加摄像头 IP","Select a device first, then add a camera IP","Prvo izaberite uređaj, pa dodajte IP kamere"],
 "inlineIpPh":["IP 地址","IP address","IP adresa"],
 "inlineNamePh":["名称（中文或塞语都可以）","Name (any language)","Naziv (bilo koji jezik)"],
 "ipExists":["这个 IP 已经在拓扑里：{where}\n仍要使用吗？","This IP is already in the topology: {where}\nUse it anyway?","Ova IP adresa već postoji u topologiji: {where}\nIpak koristiti?"],
 "ipSameDevice":["这台设备下已经有这个 IP","This device already has this IP","Ovaj uređaj već ima ovu IP adresu"],
 "ipAdded":["已添加 IP","IP added","IP adresa dodata"],
 "ipChanged":["已修改","Updated","Izmenjeno"],
 "renamed":["名称已修改","Name updated","Naziv je izmenjen"],
 "delSummary":["删除「{name}」？\n将一并删除 {d} 台下级设备、{i} 个 IP。","Delete “{name}”?\nThis also deletes {d} child devices and {i} IPs.","Obrisati „{name}“?\nBiće obrisano i {d} podređenih uređaja i {i} IP adresa."],
 "delIp":["删除 IP {ip}「{name}」？","Delete IP {ip} “{name}”?","Obrisati IP {ip} „{name}“?"],
 "titleDel":["只删标题，保留 IP","Delete title only, keep IPs","Obriši samo naslov, zadrži IP"],
 "titleDelAll":["删除标题和 IP","Delete title and IPs","Obriši naslov i IP adrese"],
 "titleAsk":["只删除标题「{name}」？\n下面的内容都保留，直接归到 {up}（IP：{i}，设备：{d}）。","Delete only the title “{name}”?\nEverything below it is kept and goes directly under {up} (IPs: {i}, devices: {d}).","Obrisati samo naslov „{name}“?\nSve ispod njega ostaje i ide direktno pod {up} (IP adrese: {i}, uređaji: {d})."],
 "titleAllAsk":["删除标题「{name}」和它下面的全部内容？\n会删掉的 IP：{i}，设备：{d}。\n只想去掉标题，请点「取消」，再点「只删标题，保留 IP」。","Delete the title “{name}” and everything below it?\nIPs deleted: {i}, devices deleted: {d}.\nTo remove only the title, click Cancel, then “Delete title only, keep IPs”.","Obrisati naslov „{name}“ i sve ispod njega?\nBriše se IP adresa: {i}, uređaja: {d}.\nZa brisanje samo naslova kliknite Otkaži, pa „Obriši samo naslov, zadrži IP“."],
 "titleDone":["标题已删除，IP 都保留","Title deleted, IPs kept","Naslov je obrisan, IP adrese su zadržane"]
});
const uxFill=(s,v)=>s.replace(/\{(\w+)\}/g,(_,k)=>v[k]??'');
function uxBusy(){return projectWriting||photoBusy||!!document.querySelector('dialog[open]:not(#drawingDialog)')}
function uxDevice(n){return n?path(n.id,indexes().map).reverse().find(x=>x.code):null}
function uxCounts(n){
 const {groups}=indexes(),ids=branch(n.id,groups);let d=0,i=0;
 for(const x of data)if(ids.has(x.id)){if(x.id!==n.id&&x.code)d++;if(x.ip)i++}
 return {d,i};
}
function deleteMessage(n){
 if(n.ip&&!n.code)return uxFill(t('delIp'),{ip:n.ip,name:label(n)});
 const c=uxCounts(n);if(isTitle(n))return uxFill(t('titleAllAsk'),{name:label(n),d:c.d,i:c.i});
 return uxFill(t('delDevAsk'),{name:(n.code?n.code+' ':'')+label(n),d:c.d,i:c.i});
}
// 分组标题：设备下面给一组 IP 起的名字，自己没有编号和 IP（用户 2026-12-26）
function isTitle(n){return !!(n&&n.parent&&!n.code&&!n.ip&&!n.pool&&!n.areaSlot&&data.some(x=>x.parent===n.id))}
// 只去掉标题：下一级顶上它的位置，直接归到它的上级；标题自己的照片和区域划分也交给它们，不丢
function removeTitle(id){
 if(uxBusy()||window.mbGuard())return;
 const {map}=indexes(),n=map.get(id);if(!isTitle(n))return;
 const up=map.get(n.parent),c=uxCounts(n),name=label(n);
 if(!confirm(uxFill(t('titleAsk'),{name,up:relationLabel(up),d:c.d,i:c.i}))){notifyAction(null,'cancelled');return}
 const area=Object.fromEntries(['area','areaEn','areaSr','areaReview','areaPlant','areaRow','areaStop'].filter(k=>n[k]!==undefined).map(k=>[k,n[k]]));
 const base=data.map(x=>x.below===id?{...x,below:n.below??null}:x),kids=base.filter(x=>x.parent===id).map(x=>({...(x.area||x.areaStop?{}:area),...x,parent:n.parent}));
 const next=base.flatMap(x=>x.id===id?kids:x.parent===id?[]:x.id===n.parent&&photoRefs(n).length?[{...x,photoRefs:[...new Set([...photoRefs(x),...photoRefs(n)])]}]:[x]);
 if(!save(next,'deleted')){notifyAction(false,'delFail',t(status));return}
 if(selected===id)selected=n.parent;
 render();notifyAction(true,'titleDone',name);
}
function nameField(n){return n.ip?'name':['name','en','sr'][lang]}
function pnlBtn(key,fn,cls,text){const b=button(text||t(key),e=>{e?.stopPropagation?.();tbClose();fn()},'ux-btn'+(cls?' '+cls:''));return b}
// 统一的保存入口：patch 一个节点
function pnlPatch(id,fields,msg,detailText){
 const n=indexes().map.get(id);if(!n)return false;
 const patched={...n,...fields};
 if('name' in fields||'en' in fields||'sr' in fields){delete patched.sourceName;delete patched.nameReview}
 let next;try{next=validate(data.map(x=>x.id===id?patched:x))}catch{notifyAction(false,'saveFailed');return false}
 if(save(next,'saved')){render();notifyAction(true,msg,detailText||'');return true}
 notifyAction(false,'saveFailed',t(status));return false;
}
function ipUsable(addr,dev,selfId){
 if(!ipOK(addr)){notifyAction(false,'ipInvalid');return false}
 if(data.some(x=>x.parent===dev.id&&x.ip===addr&&x.id!==selfId)){notifyAction(false,'ipSameDevice');return false}
 const {map}=indexes(),same=data.filter(x=>x.ip===addr&&!x.pool&&x.id!==selfId);
 if(same.length&&!confirm(uxFill(t('ipExists'),{where:same.map(x=>path(x.id,map).map(label).join(' / ')).join('；')})))return false;
 return true;
}
// ① “新增”“撤回”在上方工具栏；面板顶部固定标题、删除和关闭
const pnlBar=el('div');pnlBar.id='pnlBar';
const pnlAdd=button('',()=>togglePnlMenu(),'primary'),pnlMove=pnlBtn('actMove',()=>{const d=selectedDevice();if(d)startMove(d.id)});
const pnlDel=pnlBtn('actDelete',()=>$('remove').onclick(),'danger'),pnlClose=pnlBtn('closeDrawing',()=>closePanel());
pnlAdd.id='pnlAdd';pnlDel.id='pnlDel';pnlClose.id='pnlClose'; // 移动统一走面板里的“移动”（批量改，1 台也可以）
const pnlMenu=el('div');pnlMenu.id='pnlMenu';pnlMenu.className='tb-menu';pnlMenu.hidden=true;$('undoChange').before(pnlAdd);$('search').after(pnlMenu);
const aside=$('detail').closest('aside');aside.classList.add('edit-panel');
pnlBar.append(aside.querySelector('h2'),pnlDel,pnlClose);aside.prepend(pnlBar);
// 工具栏的下拉菜单：贴着按钮打开，不超出屏幕；点别处或按 Esc 收起
const tbMenus=[[pnlAdd,pnlMenu],[$('ioBtn'),$('ioMenu')]];
function tbClose(){let was=false;for(const [b,m] of tbMenus){was||=!m.hidden;m.hidden=true;b.setAttribute('aria-expanded','false')}return was}
function tbOpen(b,m){
 tbClose();m.hidden=false;b.setAttribute('aria-expanded','true');
 const nav=m.offsetParent.getBoundingClientRect(),r=b.getBoundingClientRect();
 m.style.maxHeight=Math.max(180,innerHeight-r.bottom-12)+'px';m.style.top=r.bottom-nav.top+4+'px';m.style.left=Math.max(8,Math.min(r.left,document.documentElement.clientWidth-m.offsetWidth-8))-nav.left+'px';
 m.querySelector('button:not(:disabled)')?.focus();
}
$('ioBtn').onclick=()=>{if($('ioMenu').hidden)tbOpen($('ioBtn'),$('ioMenu'));else tbClose()};
$('ioMenu').addEventListener('click',e=>{if(e.target.closest('button'))tbClose()},true);
function togglePnlMenu(){
 if(!pnlMenu.hidden){tbClose();return}
 if(uxBusy())return;
 const dev=selectedDevice();
 pnlMenu.replaceChildren(
  pnlBtn('addArea',()=>$('addRegion').onclick()),
  pnlBtn('addDev',()=>openBelow(dev?.id||null)),
  pnlBtn('addCam',()=>pnlNewIpRow(),'primary'));
 tbOpen(pnlAdd,pnlMenu);
}
document.addEventListener('pointerdown',e=>{if(!tbMenus.some(x=>x.some(y=>y.contains(e.target))))tbClose()},true);
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;const b=tbMenus.find(x=>!x[1].hidden)?.[0];if(tbClose()){e.preventDefault();b.focus()}});
function pnlSync(){
 const n=indexes().map.get(selected),busy=projectWriting||photoBusy;
 for(const [b,k] of [[pnlAdd,'addMenu'],[pnlMove,'actMove'],[pnlDel,'actDelete'],[pnlClose,'closeDrawing']])b.textContent=t(k);
 pnlAdd.disabled=busy;pnlMove.disabled=busy||!selectedDevice();pnlDel.disabled=busy||!n;
}
// ② 面板内容：选中对象的名称 / 区域 / 上联 / IP 表格 / 照片
let pnlPendingNew=false;
function pnlInput(value,ph,onCommit,key){
 const i=el('input');i.value=value||'';i.placeholder=ph||'';i.autocomplete='off';i.dataset.pk=key;
 i.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();i.blur()}if(e.key==='Escape'){e.preventDefault();i.value=value||'';i.blur()}};
 i.onchange=()=>onCommit(i.value.trim(),i);
 return i;
}
function pnlField(title,...content){const w=el('div');w.className='pnl-field';w.append(el('label',title),...content);return w}
// 到上联设备的线：点一下就改
function cableField(n,up){
 const ix=moveIndex(data),now=cableKind(n.cable,ix.area(n.id)?.area===ix.area(up.id)?.area),box=el('div');
 box.className='pnl-cable';box.setAttribute('role','group');box.setAttribute('aria-label',t('cable'));
 for(const k of Object.keys(LINK_KEY)){
  const b=pnlBtn(LINK_KEY[k],()=>{if(k!==n.cable&&!uxBusy())pnlPatch(n.id,{cable:k},'cableDone',(n.code||'')+' · '+t(LINK_KEY[k]))});
  b.prepend(cableMark(k));b.setAttribute('aria-pressed',k===now);b.disabled=!HOST.canEdit||projectWriting||photoBusy;box.append(b)
 }
 return pnlField(t('cable'),box);
}
function cableMark(k){const i=el('i');i.className='cable-mark';i.style.borderTop='3px '+(k==='pending'?'dashed ':'solid ')+LINK_COLOR[k];return i}
function pnlRender(n,detail,map,groups){
 const focusKey=document.activeElement?.dataset?.pk,sel=document.activeElement?.selectionStart;
 const wrap=el('div');wrap.className='pnl';
 if(!n){detail.replaceChildren();return}
 const dev=n.code?n:uxDevice(n);
 const head=n.code||!dev?n:dev; // 选中 IP 时，面板显示它所属设备，并高亮这一行
 // 标题
 const cap=el('small',t(head.code?'pnlSelDev':'pnlSelNode'));
 const title=el('div',(head.code?head.code+' ':'')+label(head));title.className='pnl-title';
 wrap.append(cap,title);
 if(!head.ip||head.code)wrap.append(pnlField(t('pnlName'),pnlInput(head[nameField(head)]||label(head),'',v=>{if(v&&v!==label(head))pnlPatch(head.id,{[nameField(head)]:v},'renamed',v)},'name:'+head.id)));
 // 区域 + 上联
 const owner=path(head.id,map).reverse().find(x=>x.area||x.areaStop),up=head.parent?map.get(head.parent):null;
 const areaBox=el('div');areaBox.className='pnl-ro';areaBox.append(el('span',owner?.area?areaTitle(owner.area,owner.areaEn,owner.areaSr):'—'));
 if(owner?.area)areaBox.append(pnlBtn('pnlAreaEdit',()=>openRegionFromMap(owner.area)));
 const upBox=el('div');upBox.className='pnl-ro';upBox.append(el('span',up?relationLabel(up):'—'));
 if(head.code)upBox.append(pnlBtn('actMove',()=>window.mbStart?mbStart(head.id):startMove(head.id)));
 const two=el('div');two.className='pnl-two';two.append(pnlField(t('pnlArea'),areaBox),pnlField(t('pnlUp'),upBox));wrap.append(two);
 if(head.code&&up)wrap.append(cableField(head,up));
 // IP 表格
 if(dev){
  const ips=[];(function walk(pid,depth){for(const x of groups.get(pid)||[]){if(x.code)continue;if(x.ip)ips.push(x);else if(groups.has(x.id)){ips.push({grp:x,depth});}walk(x.id,depth+1)}})(dev.id,0);
  const ipCount=ips.filter(x=>!x.grp).length;
  const box=el('div');box.className='pnl-ips';
  box.append(el('label',uxFill(t('pnlIps'),{n:ipCount})));
  const table=el('div');table.className='pnl-table';
  table.append(Object.assign(el('div'),{className:'pnl-row pnl-th'}));
  table.lastChild.append(el('span','IP'),el('span',t('name')),el('span',''));
  for(const x of ips){
   if(x.grp){const g=el('div');g.className='pnl-grp'+(x.grp.id===n.id?' on':'');g.append(el('span',label(x.grp)),pnlBtn('titleDel',()=>removeTitle(x.grp.id)));table.append(g);continue}
   const row=el('div');row.className='pnl-row'+(x.id===n.id?' on':'');
   const ip=pnlInput(x.ip,t('inlineIpPh'),(v,i)=>{if(v===x.ip)return;if(!ipUsable(v,dev,x.id)){i.value=x.ip;return}pnlPatch(x.id,{ip:v},'ipChanged',v)},'ip:'+x.id);
   const nm=pnlInput(label(x),t('inlineNamePh'),v=>{if(v&&v!==label(x))pnlPatch(x.id,{name:v},'renamed',v)},'nm:'+x.id);
   const del=pnlBtn('',()=>{selected=x.id;$('remove').onclick()},'danger pnl-x','×');del.title=t('pnlDelRow');
   ip.onfocus=nm.onfocus=()=>{if(selected!==x.id){selected=x.id;refreshMapSelection();for(const r of table.children)r.classList.toggle('on',r===row);window.camShow?.(row,x)}};
   ip.title=x.ip;nm.title=label(x);row.append(ip,nm,del);table.append(row);window.camMark?.(row,x);if(x.id===n.id&&window.camShow)row.after(camDetail(x));
  }
  // 新增行
  const nrow=el('div');nrow.className='pnl-row pnl-new';nrow.hidden=!pnlPendingNew;
  const nip=el('input'),nnm=el('input');nip.placeholder=t('inlineIpPh');nnm.placeholder=t('inlineNamePh');nip.autocomplete=nnm.autocomplete='off';nip.dataset.pk='new-ip';nnm.dataset.pk='new-nm';
  const nok=pnlBtn('',()=>commitNew(),'primary pnl-x','✓');
  nrow.append(nip,nnm,nok);table.append(nrow);
  const cf=window.camForm?.(()=>nip.value.trim());if(cf){nrow.append(cf.box);cf.ch.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();commitNew()}};
   nip.onchange=()=>{const p=camPoolOf(nip.value.trim());if(p){if(!nnm.value.trim()&&camNamed(p))nnm.value=label(p);cf.prefill(p);notifyAction(true,'camFromPool',p.ip)}else cf.refresh()}}
  function commitNew(){
   const addr=nip.value.trim(),text=nnm.value.trim();
   if(!addr){pnlPendingNew=false;nrow.hidden=true;return}
   if(cf&&!cf.check()){notifyAction(false,'saveFailed',cf.box.querySelector('.cam-warn').textContent);cf.ch.focus();return}
   if(!ipUsable(addr,dev,null)){nip.focus();return}
   const node={id:crypto.randomUUID(),parent:dev.id,ip:addr,name:text||addr,en:'',sr:'',...cf?.value()};cf?.done();
   let next;try{next=validate(data.concat(node))}catch{notifyAction(false,'saveFailed');return}
   if(save(next,'saved')){pnlPendingNew=true;selected=dev.id;render();notifyAction(true,'ipAdded',addr+' · '+(text||addr));document.querySelector('[data-pk="new-ip"]')?.focus()}
   else notifyAction(false,'saveFailed',t(status));
  }
  for(const i of [nip,nnm])i.onkeydown=e=>{
   if(e.key==='Enter'){e.preventDefault();if(i===nip&&!nnm.value.trim())nnm.focus();else commitNew()}
   if(e.key==='Escape'){e.preventDefault();pnlPendingNew=false;nrow.hidden=true}
  };
  box.append(table,pnlBtn('pnlAddRow',()=>pnlNewIpRow(),'pnl-addrow'));
  wrap.append(box);
 }else wrap.append(el('small',t('pnlNoDev')));
 // 更多字段（原来的完整修改窗口）+ 照片
 wrap.append(pnlBtn('pnlMoreEdit',()=>showEditor(indexes().map.get(head.id)),'pnl-more'));
 wrap.append(gallery(head,map));
 detail.replaceChildren(wrap);
 if(focusKey){const f=detail.querySelector('[data-pk="'+focusKey+'"]');if(f){f.focus();try{if(sel!=null)f.setSelectionRange(sel,sel)}catch{}}}
}
function pnlNewIpRow(){
 const dev=selectedDevice();
 if(!dev){notifyAction(false,'pickDeviceFirst');return}
 if(uxBusy())return;
 const cur=indexes().map.get(selected);if(!(cur&&(cur.id===dev.id||(cur.parent===dev.id&&cur.ip))))selected=dev.id;
 pnlPendingNew=true;pnlLastSel=dev.id;render();
 const r=document.querySelector('#detail .pnl-new');if(r){r.hidden=false;r.scrollIntoView({block:'nearest'});r.querySelector('input').focus()}
}
let pnlLastSel=null;
window.renderPanel=(n,detail,map,groups)=>{const d=selectedDevice()?.id||selected;if(d!==pnlLastSel){pnlPendingNew=false;pnlLastSel=d}pnlSync();pnlRender(n,detail,map,groups)};

Object.assign(copy,{
 "tabMap":["拓扑图","Topology map","Mapa topologije"],
 "tabList":["设备清单（批量改）","Device list (bulk edit)","Lista uređaja (grupna izmena)"],
 "lsFilter":["筛选：编号 / 名称 / 区域","Filter: code / name / area","Filter: oznaka / naziv / oblast"],
 "lsAllAreas":["全部区域","All areas","Sve oblasti"],
 "lsCode":["编号","Code","Oznaka"],"lsName":["名称","Name","Naziv"],"lsArea":["区域","Area","Oblast"],"lsUp":["上联设备","Uplink","Nadređeni"],
 "lsIps":["IP 数","IPs","IP"],"lsKids":["下级设备","Child devices","Podređeni"],
 "lsSel":["已选 {n} 台","{n} selected","Izabrano: {n}"],
 "lsSetArea":["改区域为","Set area to","Postavi oblast"],"lsSetUp":["改上联到","Set uplink to","Postavi nadređeni"],
 "lsApply":["应用","Apply","Primeni"],"lsClear":["取消选择","Clear selection","Poništi izbor"],
 "lsFollow":["（跟随上联设备）","(follow uplink)","(prati nadređeni)"],
 "lsNewArea":["＋ 新建区域…","＋ New area…","＋ Nova oblast…"],
 "lsNewAreaAsk":["新区域的名称（中文）：","Name of the new area:","Naziv nove oblasti:"],
 "lsTop":["（顶层，无上联）","(top level, no uplink)","(najviši nivo)"],
 "lsPick":["— 请选择 —","— choose —","— izaberite —"],
 "lsExport":["⤓ 导出表格","⤓ Export table","⤓ Izvezi tabelu"],"lsImport":["⤒ 导入表格","⤒ Import table","⤒ Uvezi tabelu"],
 "lsHint":["勾选多台设备后，在上方一次改区域或上联；也可以直接改某一行。每次改动先预览，确认后才保存，可以撤回。","Tick several devices and change their area or uplink at once, or edit a single row. Every change is previewed first and can be undone.","Označite više uređaja i promenite oblast ili nadređeni odjednom. Svaka izmena se prvo prikazuje i može se opozvati."],
 "lsPreview":["将要修改 {n} 台设备（含随迁的 {i} 个 IP）：","{n} devices will change ({i} IPs move with them):","Menja se {n} uređaja ({i} IP adresa ide sa njima):"],
 "lsNoChange":["没有需要修改的内容","Nothing to change","Nema izmena"],
 "lsDone":["已批量修改","Bulk change saved","Grupna izmena sačuvana"],
 "lsLoop":["不能把设备接到它自己的下级下面","A device cannot be connected under its own child","Uređaj ne može ispod svog podređenog"],
 "lsImpBad":["文件里没有找到「编号」列","No “编号/Code” column found in the file","Kolona „Oznaka“ nije pronađena"],
 "lsImpUnknown":["以下编号在拓扑里不存在，已跳过：","These codes are not in the topology and were skipped:","Ove oznake ne postoje i preskočene su:"],
 "lsMore":["…另有 {n} 项","…and {n} more","…i još {n}"]
});
function lsIx(nodes){return moveIndex(nodes)}
function lsAreaOf(ix,id){return ix.area(id)?.area||''}
function lsDevLabel(n){return n?n.code+' · '+label(n):t('lsTop')}
function lsAreas(){const seen=new Map();for(const n of data)if(n.area&&!seen.has(n.area))seen.set(n.area,n);return seen}
function lsAreaOptions(sel,current,withPick){
 sel.replaceChildren();
 if(withPick)sel.append(new Option(t('lsPick'),'?'));
 sel.append(new Option(t('lsFollow'),''));
 for(const [name,n] of lsAreas())sel.append(new Option(areaTitle(name,n.areaEn,n.areaSr),name));
 sel.append(new Option(t('lsNewArea'),'+new'));
 sel.value=current;
}
function lsUpOptions(sel,current,withPick){
 sel.replaceChildren();
 if(withPick)sel.append(new Option(t('lsPick'),'?'));
 sel.append(new Option(t('lsTop'),''));
 for(const n of lsDevices())sel.append(new Option(lsDevLabel(n),n.id));
 sel.value=current;
}
function lsDevices(){
 const {groups}=indexes(),out=[];
 (function walk(p){for(const n of groups.get(p)||[]){if(n.code)out.push(n);walk(n.id)}})(null);
 return out;
}
// 生成修改计划：changes = [{id, parent?, area?}]；area: 区域名 / ''（跟随上联）/ {area,areaEn,areaSr}（新建）
function lsPlan(changes){
 let nodes=data;
 for(const c of changes){
  const ix=lsIx(nodes),n=ix.map.get(c.id);if(!n)continue;
  const parent=c.parent!==undefined?c.parent:n.parent;
  const sib=(ix.groups.get(n.parent)||[]),pos=sib.findIndex(x=>x.id===n.id),before=parent===n.parent?sib[pos+1]?.id:undefined;
  let destOwner;
  if(c.area!==undefined){
   if(c.area==='')destOwner=parent?ix.area(parent):null;
   else if(typeof c.area==='object')destOwner=c.area;
   else destOwner=nodes.find(x=>x.area===c.area);
  }else if(c.parent===undefined)continue;
  if(parent&&(parent===n.id||branch(n.id,ix.groups).has(parent)))throw Error('lsLoop');
  const keep=c.area===undefined; // 只改上联：区域保持不变
  const plan=movePlan(nodes,{id:n.id,parent:parent||null,destOwner:keep?undefined:(destOwner||undefined),keep,edges:[],before});
  nodes=plan.next;
 }
 return nodes;
}
function lsDiff(next){
 const a=lsIx(data),b=lsIx(next),lines=[];let ips=0;
 for(const n of data){
  if(!n.code)continue;const m=b.map.get(n.id);if(!m)continue;
  const parts=[];
  const oa=lsAreaOf(a,n.id),na=lsAreaOf(b,n.id);if(oa!==na)parts.push(t('lsArea')+'：'+(oa||'—')+' → '+(na||'—'));
  if(n.parent!==m.parent)parts.push(t('lsUp')+'：'+lsDevLabel(a.map.get(n.parent))+' → '+lsDevLabel(b.map.get(m.parent)));
  if(parts.length){lines.push(n.code+' '+label(n)+'\n    '+parts.join('；'));ips+=(b.groups.get(n.id)||[]).filter(x=>x.ip&&!x.code).length}
 }
 return {lines,ips};
}
function lsCommit(changes,extraNote){
 if(uxBusy())return false;
 let next;
 try{next=lsPlan(changes)}catch(e){data=shown;notifyAction(false,e.message==='lsLoop'||e.message==='loopError'?'lsLoop':'saveFailed');return false}
 const {lines,ips}=lsDiff(next);
 if(!lines.length){notifyAction(null,'lsNoChange');return false}
 const shown=lines.slice(0,25);if(lines.length>25)shown.push(uxFill(t('lsMore'),{n:lines.length-25}));
 if(!confirm((extraNote?extraNote+'\n\n':'')+uxFill(t('lsPreview'),{n:lines.length,i:ips})+'\n\n'+shown.join('\n'))){notifyAction(null,'cancelled');return false}
 if(save(next,'saved')){multi.clear();render();notifyAction(true,'lsDone',lines.length+' · '+t('undoChange'));return true}
 notifyAction(false,'saveFailed',t(status));return false;
}
// 新建区域：名称和所属车间一起填。取消返回 null
const newAreaDlg=document.createElement('dialog');newAreaDlg.id='newAreaDialog';document.body.append(newAreaDlg);
function askNewArea(){
 return new Promise(done=>{
  const form=el('form'),name=el('input'),plant=plantSelect(el('select')),row=rowSelect(el('select')),err=el('p'),a=el('label',t('lsNewAreaAsk')),b=el('label',t('plantLabel')),c=el('label',t('rowLabel')),foot=el('footer'),ok=button(t('areaApply'),()=>{},'primary');
  ok.type='submit';err.className='error';name.autocomplete='off';a.append(name);b.append(plant);c.append(row);name.oninput=()=>plantGuess(name,plant);
  foot.append(button(t('cancel'),()=>newAreaDlg.close()),ok);form.append(el('h2',t('areaCreateTitle')),a,b,el('small',t('plantHint')),c,el('small',t('rowHint')),err,foot);
  let result=null;newAreaDlg.onclose=()=>done(result);
  form.onsubmit=e=>{e.preventDefault();const zh=name.value.trim();
   if(!zh){err.textContent=t('areaRequired');name.focus();return}
   if(data.some(n=>n.area&&normalize(n.area)===normalize(zh))){err.textContent=t('areaNameTaken');name.focus();return}
   if(!plant.value){err.textContent=t('plantAsk');plant.focus();return}
   result={area:zh,areaEn:'',areaSr:'',areaPlant:plant.value,areaRow:row.value};newAreaDlg.close();
  };
  newAreaDlg.replaceChildren(form);newAreaDlg.showModal();name.focus();
 });
}
// ===== 地图多选（Ctrl 点选 / Shift 框选）+ 右侧面板批量改区域、上联 =====
Object.assign(copy,{
 "mbTitle":["批量修改 · 已选 {n} 台设备","Bulk edit · {n} devices selected","Grupna izmena · izabrano {n}"],
 "mbHow":["按住 Ctrl 点设备可加选 / 取消；按住 Shift 在图上拖动可框选","Ctrl+click to add/remove devices; Shift+drag on the map to box-select.","Ctrl+klik dodaje/uklanja; Shift+prevlačenje za izbor okvirom."],
 "mbHowShort":["多选：Ctrl+点击 / Shift+拖动框选","Multi-select: Ctrl+click / Shift+drag","Višestruki izbor: Ctrl+klik / Shift+prevlačenje"],
 "mbArea":["改区域为","Set area to","Postavi oblast"],"mbUp":["改上联到","Set uplink to","Postavi nadređeni"],
 "mbApply":["预览并应用","Preview & apply","Pregled i primena"],"mbClear":["取消多选","Clear selection","Poništi izbor"],
 "mbAdded":["已加入多选","Added to selection","Dodato u izbor"],"mbBoxed":["框选到设备","Devices selected","Izabrani uređaji"],
 "mbNoDev":["这里没有设备","No device here","Nema uređaja"],
 "mbAreaNote":["只改区域，连线不变","Changes the area only; wiring stays","Menja samo oblast; veze ostaju"],
 "mbUpNote":["只改连线，区域不变；选中设备之间原有的串联保留","Changes wiring only; areas stay; links between selected devices are kept","Menja samo veze; oblasti ostaju"],
 "mbSearchArea":["搜索区域…","Search area…","Pretraži oblast…"],"mbSearchDev":["搜索编号 / 名称 / 区域…","Search code / name / area…","Pretraži oznaku / naziv / oblast…"],
 "mbPreviewOn":["预览中：图上已显示改后的样子，还没保存","Preview: the map shows the result; not saved yet","Pregled: mapa prikazuje rezultat; nije sačuvano"],
 "mbPreviewOff":["已取消预览，图已复原","Preview cancelled","Pregled otkazan"],
 "mbInPreview":["正在预览，请先点“应用”或“取消”","Previewing — apply or cancel first","Pregled je u toku — primenite ili otkažite"],
 "mbBannerText":["预览中 · 尚未保存","Preview · not saved","Pregled · nije sačuvano"],
 "mbBannerCount":["橙色框是要改动的 {n} 台设备","{n} devices to change are outlined in orange","{n} uređaja za izmenu označeno narandžasto"],
 "mbAppliedNote":["✓ 已应用：{n} 台设备已修改（橙色框）。可以继续改，或点“撤回”","✓ Applied: the {n} changed devices are outlined in orange","✓ Primenjeno: {n} izmenjenih uređaja označeno narandžasto"],
 "mbNoMatch":["没有匹配项","No match","Nema rezultata"],
 "mbBothHint":["选好区域或上联，图上马上显示改后的样子；两项可以都改，最后点一次“应用”","Pick an area and/or uplink — the map previews at once; apply once at the end","Izaberite oblast i/ili nadređeni — mapa odmah prikazuje; primenite jednom na kraju"],"mbClearPick":["不改这一项","Don't change this","Ne menjaj"],
 "mbPrevBoth":["预览：","Preview:","Pregled:"],
 "mbPickFirst":["请先选择区域或上联（至少一项）","Pick an item in the list first","Prvo izaberite stavku"],
 "mbPreviewBtn":["预览","Preview","Pregled"],"mbDoApply":["应用","Apply","Primeni"],
 "mbPrevArea":["预览：改区域为","Preview: set area to","Pregled: oblast"],"mbPrevUp":["预览：改上联到","Preview: set uplink to","Pregled: nadređeni"]
});
const multi=new Set();
function multiDev(id){const n=indexes().map.get(id);return n?.code?n:uxDevice(n)}
window.multiToggle=id=>{
 if(!HOST.canEdit)return;
 if(window.mbGuard())return;
 const d=multiDev(id);if(!d){notifyAction(null,'mbNoDev');return}
 if(!multi.size&&selected){const cur=multiDev(selected);if(cur&&cur.id!==d.id)multi.add(cur.id)}
 multi.has(d.id)?multi.delete(d.id):multi.add(d.id);mbChanged=new Set();
 selected=d.id;render();notifyAction(true,'mbAdded',multi.size+'');
};
window.multiClearOnClick=()=>{if(window.mbPreviewing)return;mbChanged=new Set();if(multi.size)multi.clear()};
// 地图上的多选高亮
function multiPaint(){
 svg.querySelector('#multiLayer')?.remove();
 const changed=mbPreview?.ids||mbChanged;
 if(!multi.size&&!changed.size)return;
 const NS='http://www.w3.org/2000/svg',g=document.createElementNS(NS,'g');g.id='multiLayer';g.setAttribute('pointer-events','none');
 const box=(id,pad,attrs)=>{const b=boundsByNode.get(id);if(!b)return;const r=document.createElementNS(NS,'rect');
  for(const [k,v] of Object.entries({x:b.x-pad,y:b.y-pad,width:b.w+2*pad,height:b.h+2*pad,rx:8,'vector-effect':'non-scaling-stroke',...attrs}))r.setAttribute(k,v);g.append(r)};
 for(const id of changed)if(!multi.has(id))box(id,6,{fill:'#ff8c1a33',stroke:'#ff8c1a','stroke-width':4});
 for(const id of multi)box(id,4,{fill:'#ff8c1a33',stroke:'#ff8c1a','stroke-width':4});
 svg.append(g);
}
window.multiPaint=multiPaint;
// Shift + 拖动 框选
const boxEl=el('div');boxEl.id='multiBox';boxEl.hidden=true;$('drawingPanel').append(boxEl);
let boxDrag=null;
svg.addEventListener('pointerdown',e=>{
 if(!HOST.canEdit||!e.shiftKey||e.button!==0||moveSession)return;
 if(window.mbPreviewing){e.stopImmediatePropagation();e.preventDefault();window.mbGuard();return}
 e.stopImmediatePropagation();e.preventDefault();
 boxDrag={x:e.clientX,y:e.clientY,id:e.pointerId};svg.setPointerCapture(e.pointerId);
},true);
svg.addEventListener('pointermove',e=>{
 if(!boxDrag||e.pointerId!==boxDrag.id)return;e.stopImmediatePropagation();
 const host=$('drawingPanel').getBoundingClientRect(),x1=Math.min(boxDrag.x,e.clientX),y1=Math.min(boxDrag.y,e.clientY);
 Object.assign(boxEl.style,{left:(x1-host.left)+'px',top:(y1-host.top)+'px',width:Math.abs(e.clientX-boxDrag.x)+'px',height:Math.abs(e.clientY-boxDrag.y)+'px'});boxEl.hidden=false;
},true);
svg.addEventListener('pointerup',e=>{
 if(!boxDrag||e.pointerId!==boxDrag.id)return;e.stopImmediatePropagation();
 const a=modelPoint(boxDrag.x,boxDrag.y),b=modelPoint(e.clientX,e.clientY);boxDrag=null;boxEl.hidden=true;
 const r={x:Math.min(a.x,b.x),y:Math.min(a.y,b.y),r:Math.max(a.x,b.x),b:Math.max(a.y,b.y)};
 if(r.r-r.x<1&&r.b-r.y<1)return;
 const map=indexes().map;let added=0;
 for(const [id,bx] of boundsByNode){const n=map.get(id);if(!n?.code)continue;
  const cx=bx.x+bx.w/2,cy=bx.y+bx.h/2;if(cx>=r.x&&cx<=r.r&&cy>=r.y&&cy<=r.b&&!multi.has(id)){multi.add(id);added++}}
 if(!added&&!multi.size){notifyAction(null,'mbNoDev');return}
 mbChanged=new Set();render();notifyAction(true,'mbBoxed',multi.size+'');
},true);
// 可搜索的下拉框：点击搜索框才弹出选项
function pickList(items,ph,init,onPick){
 const w=el('div');w.className='pick';
 const q=el('input');q.type='text';q.placeholder=ph;q.autocomplete='off';
 const list=el('div');list.className='pick-list';list.hidden=true;
 const clr=el('button','×');clr.type='button';clr.className='pick-clr';clr.title=t('mbClearPick');clr.hidden=true;
 let val=null,shown=[],act=-1;
 const fill=()=>{
  const tk=val!==null?[]:fzTokens(q.value);
  shown=fzRank(items,it=>it.search||[it.text],tk).map(r=>r.it);act=-1;
  list.replaceChildren(...shown.map((it,i)=>{const d=el('div');d.append(fzMark(it.text,tk));d.className='pick-opt'+(it.disabled?' off':'')+(it.value===val?' cur':'');
   d.onmousedown=e=>{e.preventDefault();if(!it.disabled)choose(it)};return d}));
  if(!shown.length)list.append(Object.assign(el('div',t('mbNoMatch')),{className:'pick-opt off'}));
 };
 const set=it=>{val=it?it.value:null;q.value=it?it.text:'';w.classList.toggle('chosen',!!it);clr.hidden=!it};
 const choose=it=>{const old=val;set(it);list.hidden=true;q.blur();if(onPick&&old!==val)onPick(it)};
 const mark=()=>{[...list.children].forEach((d,i)=>d.classList.toggle('act',i===act));list.children[act]?.scrollIntoView({block:'nearest'})};
 q.onfocus=()=>{fill();list.hidden=false;q.select()};
 q.onclick=()=>{if(list.hidden){fill();list.hidden=false}};
 q.oninput=()=>{if(!onPick){val=null;w.classList.remove('chosen')}fill();list.hidden=false};
 q.onblur=()=>{list.hidden=true;if(onPick){const it=items.find(x=>x.value===val);q.value=it?it.text:''}else if(val===null)q.value=''};
 q.onkeydown=e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(list.hidden){fill();list.hidden=false}
   let i=act;do{i=(i+(e.key==='ArrowDown'?1:-1)+shown.length)%shown.length}while(shown[i]?.disabled&&i!==act);act=i;mark()}
  else if(e.key==='Enter'){e.preventDefault();const it=shown[act]||(shown.filter(x=>!x.disabled).length===1?shown.find(x=>!x.disabled):null);if(it&&!it.disabled)choose(it)}
  else if(e.key==='Escape'){list.hidden=true;q.blur()}
 };
 clr.onmousedown=e=>{e.preventDefault();set(null);list.hidden=true;onPick?.(null)};
 w.append(q,clr,list);
 if(init!==undefined&&init!==null){const it=items.find(x=>x.value===init);if(it)set(it)}
 Object.defineProperty(w,'value',{get:()=>val});
 return w;
}
const codeNum=c=>Number(String(c).replace(/\D/g,''))||0;
function mbDeviceItems(disabled){
 const ix=moveIndex(data);
 return data.filter(n=>n.code).sort((a,b)=>codeNum(a.code)-codeNum(b.code)||a.code.localeCompare(b.code)).map(n=>{
  const ar=lsAreaOf(ix,n.id);return {value:n.id,text:n.code+' · '+label(n)+(ar?'　〔'+ar+'〕':''),search:fzFields(n,ix),disabled:disabled.has(n.id)}}).concat([{value:'',text:t('lsTop'),search:[t('lsTop')]}]);
}
function mbAreaItems(){
 const items=[...lsAreas()].sort((a,b)=>a[0].localeCompare(b[0],'zh')).map(([name,n])=>({value:name,text:areaTitle(name,n.areaEn,n.areaSr),search:[name,n.areaEn,n.areaSr]}));
 items.unshift({value:'',text:t('lsFollow'),search:['跟随','上联','follow uplink','prati']});
 return items.concat([{value:'+new',text:t('lsNewArea'),search:['新建','new','nova']}]);
}
let mbPreview=null,mbChanged=new Set();window.mbPreviewing=false;
function mbFocus(ids){
 requestAnimationFrame(()=>{const bs=[...ids].map(i=>boundsByNode.get(i)).filter(Boolean);if(!bs.length)return;
  const x=Math.min(...bs.map(b=>b.x)),y=Math.min(...bs.map(b=>b.y)),r=Math.max(...bs.map(b=>b.x+b.w)),bt=Math.max(...bs.map(b=>b.y+b.h));
  const pad=Math.max(r-x,bt-y)*0.25+120;applyView({x:x-pad,y:y-pad,w:r-x+2*pad,h:bt-y+2*pad});multiPaint()});
}
// 当前选择：区域、上联（undefined = 不改）；一选就在图上预览，两项可以继续改，最后只点一次“应用”
let mbSel={area:undefined,up:undefined};
function mbBase(){return mbPreview?mbPreview.base:data}
function mbContext(ids){const ix=moveIndex(data),out=new Set(ids),areas=new Set();for(const id of ids){const n=ix.map.get(id);if(!n)continue;if(n.parent)out.add(n.parent);const a=ix.area(id)?.area;if(a)areas.add(a)}for(const n of data)if(n.code&&areas.has(ix.area(n.id)?.area))out.add(n.id);return out}
function mbUpdate(){
 const base=mbBase();
 if(mbSel.area===undefined&&mbSel.up===undefined){if(mbPreview){mbEndPreview();render();notifyAction(null,'mbPreviewOff')}return true}
 const shown=data;data=base;
 try{
  const map=indexes().map,v=mbSel.area,uv=mbSel.up;
  const roots=new Set([...multi].filter(id=>{for(let n=map.get(map.get(id)?.parent);n;n=map.get(n.parent))if(multi.has(n.id))return false;return true}));
  const changes=[...multi].map(id=>{const c={id};if(v!==undefined)c.area=v;if(uv!==undefined&&roots.has(id))c.parent=uv||null;return c});
  changes.sort((x,y)=>(y.parent!==undefined)-(x.parent!==undefined)); // 先改上联，再改区域
  let next;
  try{next=lsPlan(changes)}catch(e){data=shown;notifyAction(false,e.message==='lsLoop'||e.message==='loopError'?'lsLoop':'saveFailed');return false}
  const {lines,ips}=lsDiff(next);
  const a=lsIx(base),b=lsIx(next),ids=new Set();
  for(const n of base)if(n.code&&b.map.has(n.id)&&(lsAreaOf(a,n.id)!==lsAreaOf(b,n.id)||n.parent!==b.map.get(n.id).parent))ids.add(n.id);
  const parts=[];if(v!==undefined)parts.push(t('lsArea')+'：'+(typeof v==='object'?v.area:(v||((uv&&lsAreaOf(b,uv))||'—')+' '+t('lsFollow'))));if(uv!==undefined)parts.push(t('lsUp')+'：'+(uv?lsDevLabel(map.get(uv)):t('lsTop')));
  mbChanged=new Set();
  if(!lines.length){mbPreview=null;window.mbPreviewing=false;document.body.classList.remove('mb-previewing');data=base;render();notifyAction(null,'lsNoChange');return true}
  mbPreview={target:parts.join('；'),next,lines,ips,ids,base};
  window.mbPreviewing=true;data=next;document.body.classList.add('mb-previewing');render();mbFocus(mbContext([...ids,...multi]));
  notifyAction(true,'mbPreviewOn');return true;
 }catch(e){data=shown;throw e}
}
function mbEndPreview(){const p=mbPreview;mbPreview=null;window.mbPreviewing=false;document.body.classList.remove('mb-previewing');if(p)data=p.base;return p}
function mbCancel(){mbSel={area:undefined,up:undefined};if(!mbPreview){render();return}const p=mbEndPreview();if(p.area)areaSel=p.area.from;render();notifyAction(null,'mbPreviewOff')}
function mbApply(){
 const p=mbEndPreview();if(!p)return;mbSel={area:undefined,up:undefined};
 if(save(p.next,'saved')){mbChanged=p.ids;render();mbFocus(mbContext([...p.ids,...multi]));notifyAction(true,'lsDone',p.lines.length+' · '+t('undoChange'))}
 else{render();notifyAction(false,'saveFailed',t(status))}
}
// 改区域的所属车间：和批量修改用同一个预览条
function areaPreview(next,from,name,target){
 const ix=moveIndex(data),ids=new Set(data.filter(n=>n.code&&ix.area(n.id)?.area===from).map(n=>n.id)),base=data;
 multi.clear();mbChanged=new Set();mbSel={area:undefined,up:undefined};selected=null;areaSel=name;
 mbPreview={target,next,lines:[...ids].map(id=>lsDevLabel(ix.map.get(id))),ips:0,ids,base,area:{from,name}};
 window.mbPreviewing=true;data=next;document.body.classList.add('mb-previewing');render();mbFocus(ids);notifyAction(true,'mbPreviewOn');
}
window.mbGuard=()=>{if(window.mbPreviewing){notifyAction(false,'mbInPreview');return true}return false};
// 图上方的预览提示条
const mbBanner=el('div');mbBanner.id='mbBanner';mbBanner.hidden=true;$('drawingPanel').append(mbBanner);
function mbBannerSync(){
 mbBanner.hidden=!mbPreview;if(!mbPreview)return;
 mbBanner.replaceChildren(el('b',t('mbBannerText')),el('span',mbPreview.area?mbPreview.target:uxFill(t('mbBannerCount'),{n:mbPreview.lines.length})),pnlBtn('mbDoApply',mbApply,'primary'),pnlBtn('cancel',mbCancel));
}
// 面板：批量模式
function multiPanel(detail){
 if(mbPreview&&data!==mbPreview.next){mbEndPreview();mbSel={area:undefined,up:undefined}}
 const shown=data;data=mbBase(); // 列表、下拉都按改之前的数据显示
 const map=indexes().map,ix=moveIndex(data);
 for(const id of [...multi])if(!map.has(id))multi.delete(id);
 const wrap=el('div');wrap.className='pnl';
 const title=el('div',uxFill(t('mbTitle'),{n:multi.size}));title.className='pnl-title';
 const list=el('div');list.className='mb-list';
 for(const id of [...multi].sort((x,y)=>codeNum(map.get(x).code)-codeNum(map.get(y).code))){const d=map.get(id),row=el('div');row.className='mb-item';
  row.append(el('span',d.code+' '+label(d)),el('small',lsAreaOf(ix,id)||'—'),pnlBtn('',()=>{if(window.mbGuard())return;multi.delete(id);mbChanged=new Set();render()},'danger pnl-x','×'));list.append(row)}
 wrap.append(title,el('small',t('mbHow')),list);
 if(!mbPreview&&mbChanged.size){const ok=el('div',uxFill(t('mbAppliedNote'),{n:mbChanged.size}));ok.className='mb-done';wrap.append(ok)}
 const areaItems=mbAreaItems(),devItems=mbDeviceItems(multi);
 const aInit=mbSel.area===undefined?null:(typeof mbSel.area==='object'?null:mbSel.area);
 if(typeof mbSel.area==='object'&&mbSel.area)areaItems.unshift({value:mbSel.area.area,text:mbSel.area.area+'（'+t('lsNewArea').replace(/^[＋+]\s*/,'').replace(/[…\.]+$/,'')+'）',search:mbSel.area.area});
 const pa=pickList(areaItems,t('mbSearchArea'),typeof mbSel.area==='object'&&mbSel.area?mbSel.area.area:aInit,it=>{
  const old=mbSel.area,set=v=>{mbSel.area=v;if(!mbUpdate()){mbSel.area=old;render()}};
  if(it?.value==='+new'){const base=data;void askNewArea().then(v=>{if(!v||data!==base){render();return}set(v)});return}
  set(!it?undefined:typeof old==='object'&&old&&it.value===old.area?old:it.value);
 });
 const pu=pickList(devItems,t('mbSearchDev'),mbSel.up===undefined?null:mbSel.up,it=>{
  const old=mbSel.up;mbSel.up=it?it.value:undefined;if(!mbUpdate()){mbSel.up=old;render()}
 });
 data=shown;
 const fa=el('div');fa.className='mb-act';fa.append(el('label',t('mbArea')),el('small',t('mbAreaNote')),pa);
 const fu=el('div');fu.className='mb-act';fu.append(el('label',t('mbUp')),el('small',t('mbUpNote')),pu);
 wrap.append(fa,fu);
 if(mbPreview){
  const box=el('div');box.className='mb-preview';
  box.append(el('b',t('mbPrevBoth')+'　'+mbPreview.target),el('small',uxFill(t('lsPreview'),{n:mbPreview.lines.length,i:mbPreview.ips})));
  const ul=el('div');ul.className='mb-lines';for(const l of mbPreview.lines)ul.append(el('div',l));box.append(ul);
  const acts=el('div');acts.className='ux-row';acts.append(pnlBtn('mbDoApply',mbApply,'primary'),pnlBtn('cancel',mbCancel));box.append(acts);
  wrap.append(box);
 }else{
  wrap.append(el('small',t('mbBothHint')),pnlBtn('mbClear',()=>{multi.clear();mbChanged=new Set();mbSel={area:undefined,up:undefined};render()},'pnl-more'));
 }
 detail.replaceChildren(wrap);
}
window.mbStart=id=>{if(window.mbGuard())return;multi.clear();multi.add(id);mbChanged=new Set();mbSel={area:undefined,up:undefined};selected=id;render();requestAnimationFrame(()=>document.querySelector('.mb-act input')?.scrollIntoView({block:'center'}))};
const mbPrev=window.renderPanel;
window.renderPanel=(n,detail,map,groups)=>{
 if(multi.size){pnlSync();multiPanel(detail)}else{mbPrev(n,detail,map,groups);const tip=el('small',t('mbHowShort'));tip.className='mb-tip';detail.querySelector('.pnl')?.append(tip)}
 mbBannerSync();requestAnimationFrame(multiPaint);
};

window.hitCard=(x,y)=>{try{const p=modelPoint(x,y);let best=null,ba=Infinity;
 for(const [id,b] of boundsByNode)if(p.x>=b.x&&p.x<=b.x+b.w&&p.y>=b.y&&p.y<=b.y+b.h&&b.w*b.h<ba){ba=b.w*b.h;best=id}
 return best}catch{return null}};

// ===== 模糊搜索（编号 / IP 片段 / 中英塞名称 / 区域；塞语可不打符号；多词同时匹配）=====
copy.query=["搜索：编号、IP 片段、名称或区域（塞语可不打符号）","Search: code, part of IP, name or area","Pretraga: oznaka, deo IP adrese, naziv ili oblast (bez kvačica)"];
Object.assign(copy,{"fzNone":["没有找到匹配的设备或 IP","No matching device or IP","Nema rezultata"],"fzWeak":["以下只是部分相符，「全选」不会选中，需要时单独勾选","Partial matches below: “Select all” skips them, tick them one by one","Ispod su delimična poklapanja: „Izaberi sve“ ih preskače, označite ih pojedinačno"],"fzMore":["还有 {n} 条，请多输入几个字缩小范围","{n} more — type more to narrow","Još {n} — kucajte više"]});
// 所有搜索框共用这一套匹配。空格、横线、#、括号这些算同一种分隔；不分大小写，塞语可不打符号（đ、dj、d 一样）。
// 一个词的匹配程度：5 整段相同，4 在一段的开头，3 在一个词的开头，2 开头对但后面数字没完（D1 → D10），1 在词的中间（MI → KeraMIcka）。
const FZ_SEP=/[\s\-–—_#·・,，。、()（）\[\]【】]/,fzHan=c=>/\p{Script=Han}/u.test(c),fzDigit=c=>c>='0'&&c<='9',fzLatin=c=>/\p{L}/u.test(c)&&!fzHan(c);
function fzFold(text){
 const out=[],at=[];
 [...String(text||'')].forEach((c,i)=>{
  if(FZ_SEP.test(c)){if(out.length&&out.at(-1)!==' '){out.push(' ');at.push(i)}return}
  for(const x of c.normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/đ/g,'d')){
   if(FZ_SEP.test(x)){if(out.length&&out.at(-1)!==' '){out.push(' ');at.push(i)}continue}
   if(x==='j'&&out.at(-1)==='d')continue;
   out.push(x);at.push(i);
  }
 });
 return {f:out.join(''),at};
}
// head：以横线结尾的词（MI-），只要名称以它开头的；full：写了补零的编号（D01），不再带出 D10～D19
function fzTokens(q){
 return String(q||'').normalize('NFKC').replace(/(\d)[。．](?=\d|$)/g,'$1.').trim().split(/\s+/).map(w=>{
  const raw=fzFold(w).f.trimStart(),f=raw.replace(/^d0*(\d+)$/,'d$1');return f.trim()&&{f,full:/^d0+[1-9]/.test(raw),head:/[^\s\-–—][\-–—]$/.test(w)};
 }).filter(Boolean);
}
const fzCache=new Map();
function fzFind(text,tok){
 let h=fzCache.get(text);if(!h){if(fzCache.size>20000)fzCache.clear();h=fzFold(text);h.code=/^d0+\d+$/.test(h.f)?h.f.replace(/^d0+/,'d'):null;fzCache.set(text,h)}
 const {f,at}=h,t=tok.f,n=t.length,all=[];
 if(h.code===t)return {level:5,on:at};
 if(!tok.full&&h.code&&/^d\d+$/.test(t)&&h.code.startsWith(t))return {level:2,on:at};
 for(let k=f.indexOf(t);k>=0;k=f.indexOf(t,k+1)){
  const a=f[k-1],b=f[k],c=f[k+n],start=!k||fzHan(b)||(fzDigit(b)?!fzDigit(a):!fzLatin(b)||!fzLatin(a));
  const level=k===0&&f.trimEnd().length===t.trimEnd().length?5:!start?1:fzDigit(t[n-1])&&c!==undefined&&fzDigit(c)?2:k?3:4;
  if(!(tok.full&&level===2))all.push({level,on:at.slice(k,k+n)});
 }
 if(!all.length){ // 分隔打得不一样：GF1 / GF-1，从词的开头对得上才算
  const x=t.replace(/ /g,'');if(tok.head||x.length<3&&![...x].some(fzHan))return {level:0,on:[]};
  const pos=[];let g='';[...f].forEach((c,i)=>{if(c!==' '){g+=c;pos.push(i)}});
  for(let k=g.indexOf(x);k>=0;k=g.indexOf(x,k+1)){const i=pos[k];if(!i||f[i-1]===' '||fzHan(f[i])||fzDigit(f[i])!==fzDigit(f[i-1]))return {level:1,on:pos.slice(k,k+x.length).map(i=>at[i])}}
  return {level:0,on:[]};
 }
 const level=Math.max(...all.map(m=>m.level));
 return {level,on:all.filter(m=>m.level===level).flatMap(m=>m.on)};
}
// 筛选并排序。fields(it) = {own:[自己的字段], near:[区域、所属设备]}，或直接给一个数组。
// 返回 [{it,weak}]：匹配得好的在前，weak = 只是词的中间含有、或数字没打完而另有完全相同的
function fzRank(items,fields,q){
 const tokens=Array.isArray(q)?q:fzTokens(q);if(!tokens.length)return items.map(it=>({it,weak:false}));
 let rows=[];
 for(const it of items){
  const all=fields(it),own=(all.own||all).filter(Boolean),near=(all.near||[]).filter(Boolean);let level=9,score=0;
  for(const t of tokens){
   const a=Math.max(0,...own.map(x=>fzFind(String(x),t).level)),n=Math.max(0,...near.map(x=>fzFind(String(x),t).level)),b=n===2?0:n; // 所属设备是 D10 的 IP 不算和 D1 有关
   level=Math.min(level,Math.max(a,b));if(!level)break;score+=Math.max(a*10,b?b*10-35:0);
  }
  if(level)rows.push({it,level,score});
 }
 if(tokens.some(t=>t.head)){const best=rows.some(r=>r.level>=4)?4:rows.some(r=>r.level>=3)?3:2;rows=rows.filter(r=>r.level>=best)}
 const top=Math.max(0,...rows.map(r=>r.level)),need=top>=3?3:top;
 return rows.map(r=>({...r,weak:r.level<need})).sort((a,b)=>a.weak-b.weak||b.score-a.score);
}
// 在原文中标出匹配部分
function fzMark(text,tokens){
 const chars=[...String(text||'')],hit=new Set(tokens.flatMap(t=>fzFind(String(text||''),t).on));
 const frag=document.createDocumentFragment();let buf='',on=false;
 const flush=()=>{if(!buf)return;if(on){const m=el('mark',buf);frag.append(m)}else frag.append(buf);buf=''};
 chars.forEach((c,i)=>{if(hit.has(i)!==on){flush();on=hit.has(i)}buf+=c});flush();
 return frag;
}
function fzFields(n,ix){
 const dev=n.code?n:uxDevice(n),ar=ix.area(n.id);
 return {own:[n.code,n.ip,label(n),n.name,n.en,n.sr,n.sourceName],near:[ar?.area,ar?.areaEn,ar?.areaSr,dev&&dev!==n?dev.code:'']};
}
function fzSearch(q,limit=20){
 const tokens=fzTokens(q);if(!tokens.length)return {tokens,hits:[],total:0};
 const ix=moveIndex(data),list=data.filter(n=>n.code||n.ip).map(n=>[n,codeNum(uxDevice(n)?.code||n.code)]).sort(([a,x],[b,y])=>!a.code-!b.code||x-y).map(x=>x[0]);
 const out=fzRank(list,n=>fzFields(n,ix),tokens).map(r=>r.it);
 return {tokens,hits:out.slice(0,limit),total:out.length};
}
// 顶部搜索框的下拉结果
const fzBox=el('div');fzBox.id='fzBox';fzBox.hidden=true;$('search').append(fzBox);$('search').style.position='relative';
let fzAct=-1,fzHits=[];
function fzRender(){
 const q=$('query').value,{tokens,hits,total}=fzSearch(q);fzHits=hits;fzAct=hits.length?0:-1;
 if(!tokens.length){fzBox.hidden=true;return}
 const ix=moveIndex(data);
 fzBox.replaceChildren(...hits.map((n,i)=>{
  const row=el('div');row.className='fz-row'+(i===fzAct?' act':'');
  const dev=n.code?n:uxDevice(n),ar=ix.area(n.id)?.area||'';
  const main=el('div');main.className='fz-main';
  if(n.code){const c=el('b');c.append(fzMark(n.code,tokens));main.append(c,' · ',fzMark(label(n),tokens))}
  else{const c=el('b');c.append(fzMark(n.ip,tokens));main.append(c,' · ',fzMark(label(n),tokens))}
  const sub=el('small');sub.append(...(n.pool?[t('ckPool')]:n.code||!dev?[]:[fzMark(dev.code,tokens),' '+label(dev)+'　']),fzMark(ar,tokens));
  // 匹配在没显示出来的译名、原名里时，把它写出来，不然看不出为什么会搜到
  const seen=[n.code||n.ip,label(n),ar,n.code||n.pool?'':dev?.code],f=fzFields(n,ix),best=(xs,k)=>Math.max(0,...xs.filter(Boolean).map(x=>fzFind(String(x),k).level));
  for(const why of new Set(tokens.filter(k=>best(seen,k)<best([...f.own,...f.near],k)).map(k=>[...f.own,...f.near].filter(Boolean).find(x=>fzFind(String(x),k).level===best([...f.own,...f.near],k)))))sub.append('　',fzMark(why,tokens));
  row.append(main,sub);
  row.onmousedown=e=>{e.preventDefault();fzPick(n)};
  return row;
 }));
 if(!hits.length)fzBox.append(Object.assign(el('div',t('fzNone')),{className:'fz-row off'}));
 else if(total>hits.length)fzBox.append(Object.assign(el('div',uxFill(t('fzMore'),{n:total-hits.length})),{className:'fz-row off'}));
 fzBox.hidden=false;
}
function fzPick(n){fzBox.hidden=true;window.multiClearOnClick?.();status='match';hits=[n.id];locateFromButton(n.id,!n.pool)}
$('query').addEventListener('input',fzRender);
$('query').addEventListener('focus',()=>{if($('query').value.trim())fzRender()});
$('query').addEventListener('blur',()=>{fzBox.hidden=true});
$('query').addEventListener('keydown',e=>{
 if(fzBox.hidden)return;
 if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!fzHits.length)return;fzAct=(fzAct+(e.key==='ArrowDown'?1:-1)+fzHits.length)%fzHits.length;
  [...fzBox.children].forEach((r,i)=>r.classList.toggle('act',i===fzAct));fzBox.children[fzAct]?.scrollIntoView({block:'nearest'})}
 else if(e.key==='Escape'){fzBox.hidden=true}
});
const fzOldSubmit=$('search').onsubmit;
$('search').onsubmit=e=>{e.preventDefault();const r=fzSearch($('query').value);if(r.hits.length){fzPick(r.hits[Math.max(0,fzAct)]||r.hits[0])}else fzOldSubmit.call($('search'),e)};

// 图上拖拽：拖到设备上 = 改上联；拖到区域框/区域名上 = 改区域。松手后预览，点“应用”保存。
Object.assign(copy,{
 "dndUp":["松手：连到 {t}，区域归入「{a}」，原有上下级不变","Drop: link to {t}, area → {a}; existing chain kept","Pusti: na {t}, oblast → {a}; veze ostaju"],
 "dndArea":["松手：区域改为 {t}","Drop: area → {t}","Pusti: oblast → {t}"],
 "dndNone":["拖到设备上改上联，拖到区域里改区域","Drop on a device (uplink) or inside an area","Pustite na uređaj ili u oblast"],
 "dndCount":["拖动 {n} 台设备","Dragging {n} device(s)","Prevlačenje: {n}"],
 "dndBad":["不能接到自己或自己下面的设备上","Can't link to itself or its own branch","Ne može na sebe ili svoju granu"]
});
const dndTip=el('div');dndTip.id='dndTip';dndTip.hidden=true;document.body.append(dndTip);
let dnd=null;
function dndAreaAt(p){let best=null,ba=Infinity;for(const [name,b] of areaBounds){if(p.x>=b.x&&p.x<=b.r&&p.y>=b.y&&p.y<=b.b){const a=(b.r-b.x)*(b.b-b.y);if(a<ba){ba=a;best=name}}}return best}
function dndTargetAt(e){
 const lab=document.elementFromPoint(e.clientX,e.clientY)?.closest?.('#drawingCanvas [data-area]');
 if(lab)return {kind:'area',value:lab.getAttribute('data-area')};
 const hit=window.hitCard?.(e.clientX,e.clientY),d=hit?multiDev(hit):null;
 if(d&&!dnd.ids.has(d.id)){
  const base=mbBase(),ix=moveIndex(base);
  const bad=[...dnd.ids].some(id=>branch(id,ix.groups).has(d.id));
  return {kind:bad?'bad':'up',value:d.id,dev:d};
 }
 if(d)return null;
 const ar=dndAreaAt(modelPoint(e.clientX,e.clientY));
 return ar?{kind:'area',value:ar}:null;
}
function dndPaint(){
 svg.querySelector('#dndLayer')?.remove();if(!dnd?.started)return;
 const NS='http://www.w3.org/2000/svg',g=document.createElementNS(NS,'g');g.id='dndLayer';g.setAttribute('pointer-events','none');
 const mk=(tag,attrs)=>{const r=document.createElementNS(NS,tag);for(const [k,v] of Object.entries({'vector-effect':'non-scaling-stroke',...attrs}))r.setAttribute(k,v);g.append(r);return r};
 const t=dnd.target,from=boundsByNode.get(dnd.dev);
 if(t?.kind==='up'||t?.kind==='bad'){const b=boundsByNode.get(t.value);if(b){
  mk('rect',{x:b.x-8,y:b.y-8,width:b.w+16,height:b.h+16,rx:10,fill:t.kind==='bad'?'#ff4d4d22':'#ff8c1a22',stroke:t.kind==='bad'?'#ff4d4d':'#ff8c1a','stroke-width':4,'stroke-dasharray':'8 5'});
  if(from&&t.kind==='up')mk('line',{x1:b.x+b.w/2,y1:b.y+b.h,x2:from.x+from.w/2,y2:from.y,stroke:'#ff8c1a','stroke-width':3,'stroke-dasharray':'10 6'})}}
 if(t?.kind==='area'){const b=areaBounds.get(t.value);if(b)mk('rect',{x:b.x-10,y:b.y-10,width:b.r-b.x+20,height:b.b-b.y+20,rx:12,fill:'#ff8c1a14',stroke:'#ff8c1a','stroke-width':4,'stroke-dasharray':'12 6'})}
 svg.append(g);
}
function dndTipSync(e){
 const g=dnd.target;
 const head=uxFill(t('dndCount'),{n:dnd.ids.size});
 const line=g?.kind==='up'?uxFill(t('dndUp'),{t:lsDevLabel(g.dev),a:lsAreaOf(moveIndex(mbBase()),g.value)||'—'}):g?.kind==='area'?uxFill(t('dndArea'),{t:g.value}):g?.kind==='bad'?t('dndBad'):t('dndNone');
 dndTip.replaceChildren(el('b',head),el('span',line));dndTip.className=g?.kind==='bad'?'bad':g?'ok':'';
 Object.assign(dndTip.style,{left:(e.clientX+16)+'px',top:(e.clientY+14)+'px'});dndTip.hidden=false;
}
svg.addEventListener('pointerdown',e=>{
 dnd=null;
 if(!HOST.canEdit||e.button!==0||e.shiftKey||e.ctrlKey||e.metaKey||moveSession||!e.isPrimary)return;
 if(e.target.closest?.('[data-area],[data-add-area],[data-edit-area]'))return;
 const hit=e.target.getAttribute?.('data-id')||window.hitCard?.(e.clientX,e.clientY),d=hit?multiDev(hit):null;
 if(!d)return;
 // 预览中只能拖已选中的设备（在当前预览上继续改）
 if(window.mbPreviewing&&!multi.has(d.id))return;
 dnd={dev:d.id,x:e.clientX,y:e.clientY,pid:e.pointerId,started:false,target:null,ids:null,touch:e.pointerType==='touch',t0:e.timeStamp};
},true);
svg.addEventListener('pointermove',e=>{
 if(!dnd||e.pointerId!==dnd.pid)return;
 if(!dnd.started){
  const far=Math.hypot(e.clientX-dnd.x,e.clientY-dnd.y);
  // 手机：手指直接划 = 平移图纸；按住不动约 0.5 秒再拖，才是拖设备改上联 / 区域（用户 2026-12-23）
  if(dnd.touch){
   if(e.timeStamp-dnd.t0<500){if(far>=3)dnd=null;return}
   e.stopImmediatePropagation();
  }
  if(far<8)return;
  dnd.started=true;drag=null; // 停止平移
  dnd.ids=multi.has(dnd.dev)?new Set(multi):new Set([dnd.dev]);
  document.body.classList.add('dnd-on');
 }
 e.stopImmediatePropagation();
 dnd.target=dndTargetAt(e);dndPaint();dndTipSync(e);
},true);
function dndEnd(){dndTip.hidden=true;document.body.classList.remove('dnd-on');const was=dnd;dnd=null;dndPaint();return was}
// 手机：两指捏合缩放（用户 2026-12-23）。第二个手指按下时停止平移和拖设备
const touchPts=new Map();let pinch=null;
svg.addEventListener('pointerdown',e=>{
 if(e.pointerType!=='touch')return;
 touchPts.set(e.pointerId,{x:e.clientX,y:e.clientY});
 if(touchPts.size!==2||!view)return;
 e.stopImmediatePropagation();if(dnd?.started)dndEnd();dnd=null;drag=null;
 const [a,b]=[...touchPts.values()];pinch={d:Math.hypot(a.x-b.x,a.y-b.y)||1,w:view.w};
},true);
svg.addEventListener('pointermove',e=>{
 if(!touchPts.has(e.pointerId))return;touchPts.set(e.pointerId,{x:e.clientX,y:e.clientY});
 if(!pinch||touchPts.size!==2)return;
 e.stopImmediatePropagation();
 const [a,b]=[...touchPts.values()],d=Math.hypot(a.x-b.x,a.y-b.y)||1;
 zoomDrawing(pinch.w*pinch.d/d/view.w,modelPoint((a.x+b.x)/2,(a.y+b.y)/2));
},true);
const touchUp=e=>{touchPts.delete(e.pointerId);if(touchPts.size<2)pinch=null};
svg.addEventListener('pointerup',touchUp,true);svg.addEventListener('pointercancel',touchUp,true);
svg.addEventListener('pointerup',e=>{
 if(!dnd||e.pointerId!==dnd.pid)return;
 if(!dnd.started){dnd=null;return}
 e.stopImmediatePropagation();drag=null;
 const d=dndEnd(),t=d.target;
 if(!t){notifyAction(null,'dndNone');return}
 if(t.kind==='bad'){notifyAction(false,'dndBad');return}
 if(!window.mbPreviewing){
  const same=d.ids.size===multi.size&&[...d.ids].every(i=>multi.has(i));
  if(!same){multi.clear();d.ids.forEach(i=>multi.add(i));mbSel={area:undefined,up:undefined}}
  mbChanged=new Set();selected=d.dev;
 }
 const old={...mbSel};
 // 拖到设备上：最上级的设备连到这台，选中设备之间的上下级不变，区域都跟随它；拖到区域上：只改区域
 if(t.kind==='up')Object.assign(mbSel,{up:t.value,area:''});else mbSel.area=t.value;
 if(!mbUpdate()){mbSel=old;render()}
},true);
svg.addEventListener('pointercancel',()=>{if(dnd)dndEnd()},true);
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&dnd?.started){e.preventDefault();dndEnd();notifyAction(null,'mbPreviewOff')}});

// ===== 摄像头信息（通道号 / 服务器 / 类型 / 型号 / 交换机位置）+ Excel 导入导出 + 待分配（2026-12-22） =====
Object.assign(copy,{
 "xlImport":["导入 Excel","Import Excel","Uvezi Excel"],"xlExport":["导出 Excel","Export Excel","Izvezi Excel"],
 "camPool":["待分配（{n}）","Unassigned ({n})","Neraspoređeno ({n})"],
 "camCh":["通道号","Channel no.","Redni broj"],"camSrv":["服务器地址","Server","Server"],"camType":["摄像头类型","Camera type","Tip kamere"],"camModel":["具体型号","Model","Model kamere"],
 "camSw":["交换机位置（整台设备共用）","Switch location (whole device)","Lokacija switch-a (ceo uređaj)"],"camSwPh":["待核对","To be checked","Za proveru"],
 "camTodo":["待补","Missing","Nedostaje"],"camOther":["＋ 其他…","＋ Other…","＋ Drugo…"],"camPick":["— 请选择 —","— choose —","— izaberite —"],
 "camAskSrv":["新服务器的 IP 地址：","New server IP address:","IP adresa novog servera:"],"camAskText":["请输入：","Enter value:","Unesite vrednost:"],
 "camBadSrv":["服务器地址不是有效的 IP","The server address is not a valid IP","Adresa servera nije ispravna"],
 "camBadCh":["通道号要填大于 0 的整数","The channel must be a whole number above 0","Redni broj mora biti ceo broj veći od 0"],
 "camTaken":["{srv} 的 {ch} 号已被占用：{who}","Channel {ch} on {srv} is used by {who}","Kanal {ch} na {srv} koristi {who}"],
 "placesHead":["这个 IP 在图上有 {n} 处，请比较后删掉多余的","This IP appears {n} times on the map; compare and delete the extra ones","Ova IP adresa je na mapi {n} puta; uporedite i obrišite višak"],
 "placeNow":["当前","Current","Trenutno"],"placeGo":["看图","Show","Prikaži"],"placeDel":["删除这一处","Delete this one","Obriši ovo mesto"],"placeNoName":["（没有名称）","(no name)","(bez naziva)"],
 "placeAsk":["从 {dev} 删除这一处 {ip}？\n其余 {n} 处会保留。","Delete {ip} from {dev}?\nThe other {n} will be kept.","Obrisati {ip} sa {dev}?\nOstalih {n} ostaje."],
 "placeDone":["已删除这一处","Deleted","Obrisano"],
 "ckPrev":["上一条","Previous","Prethodna"],"ckNext":["下一条","Next","Sledeća"],"ckLeft":["第 {i} 条，共 {n} 条","{i} of {n}","{i} od {n}"],
 "heldTag":["待核对","To confirm","Za potvrdu"],
 "heldNote":["名称和表里不一致，没有自动补；表里的名称是“{v}”","Name differs from Excel; not filled in. Excel name: “{v}”","Naziv se razlikuje od Excela; nije popunjeno. U Excelu: „{v}“"],
 "heldHead":["Excel 里的信息（名称不一致，等你核对）","Excel details (name differs, please confirm)","Podaci iz Excela (naziv se razlikuje, proverite)"],
 "heldUse":["核对无误，按表填入","Confirmed, use Excel details","Potvrđeno, preuzmi iz Excela"],"camNeedSrv":["请先选服务器，再填通道号","Choose the server first","Prvo izaberite server"],
 "camChCleared":["{ch} 号在新服务器上已被占用，请重新填通道号","Channel {ch} is taken on the new server; enter another","Kanal {ch} je zauzet na novom serveru; unesite drugi"],
 "camSaved":["摄像头信息已保存","Camera details saved","Podaci o kameri su sačuvani"],
 "camFromPool":["这个 IP 在“待分配”里，已带出 Excel 信息","Found in the unassigned list; details filled in","IP je u listi neraspoređenih; podaci su popunjeni"],
 "camPoolTitle":["待分配的摄像头","Unassigned cameras","Neraspoređene kamere"],
 "camPoolHelp":["这些 IP 在 Excel 里有，但拓扑里还没有。勾选后选一台设备，再点“分配”。不会显示在地图上，但会一起导出。","These IPs are in Excel but not on the map yet. Tick them, choose a device and assign. They are not drawn on the map but are exported.","Ove IP adrese su u Excelu, ali još nisu na mapi. Označite ih, izaberite uređaj i dodelite. Ne crtaju se na mapi, ali se izvoze."],
 "camPoolNode":["待分配 · 还没有所属设备","Unassigned · no device yet","Neraspoređeno · bez uređaja"],
 "camAssign":["分配到所选设备","Assign to device","Dodeli uređaju"],"camAssigned":["已分配 {n} 个 IP 到 {dev}","{n} IPs assigned to {dev}","{n} IP adresa dodeljeno uređaju {dev}"],
 "camTick":["请先勾选要分配的 IP","Tick the IPs first","Prvo označite IP adrese"],"camNoDev":["请选择设备","Choose a device","Izaberite uređaj"],
 "camPoolFilter":["筛选：IP / 名称 / 服务器","Filter: IP / name / server","Filter: IP / naziv / server"],"camPoolNone":["没有待分配的 IP","Nothing to assign","Nema neraspoređenih"],"camAll":["全选","Select all","Izaberi sve"],
 "camPicked":["已选 {n} 个","{n} selected","Izabrano: {n}"],"camClear":["清空已选","Clear selection","Poništi izbor"],"camPickedHead":["已勾选的（换筛选词会保留，清空筛选框会取消）","Selected (kept while you change the filter, cleared when it is emptied)","Izabrano (ostaje kad menjate filter, briše se kad ga ispraznite)"],"camAllPicked":["符合筛选的都已勾选，见上方","All matches are already selected, see above","Sva poklapanja su već izabrana, vidite iznad"],"camAskTitle":["确认把这 {n} 个 IP 分配到：","Assign these {n} IPs to:","Dodeli ovih {n} IP adresa uređaju:"],"camAskYes":["确认分配","Assign","Dodeli"],"camAskBack":["返回修改","Back","Nazad"],"childPicked":["已勾选 {n} 台","{n} selected","Izabrano: {n}"],"camClose":["关闭","Close","Zatvori"],
 "xlTitle":["导入 Excel：先看差异，确认后才写入","Import Excel: review before saving","Uvoz iz Excela: pregled pre čuvanja"],
 "xlRead":["读到 {n} 个 IP（{s} 个服务器分页）","{n} IPs read ({s} server sheets)","Učitano {n} IP adresa ({s} listova)"],
 
 "xlMissing":["拓扑里有、Excel 里没有（只提示，不删除）","On the map but not in Excel (kept)","Na mapi, ali ne u Excelu (ostaju)"],
 
 "xlSkip":["跳过的分页（没有服务器一栏）","Skipped sheets (no server column)","Preskočeni listovi"],
 "xlNoName":["没有名称","No name","Bez naziva"],
 "xlApply":["确认导入","Import","Uvezi"],"xlSame":["Excel 和拓扑一致，没有要写入的内容","No differences to import","Nema razlika za uvoz"],
 "xlDone":["Excel 导入完成","Excel import finished","Uvoz iz Excela završen"],"xlBadFile":["读不出这个文件。请确认是 .xlsx 格式，并且没有加密","This file cannot be read. Use an unencrypted .xlsx file","Datoteka se ne može pročitati. Koristite .xlsx bez lozinke"],
 "xlNoSheet":["没有找到“Server”和“IP adresa kamere”两栏","Columns “Server” and “IP adresa kamere” were not found","Kolone „Server“ i „IP adresa kamere“ nisu pronađene"],
 "xlOutTitle":["导出 Excel：检查缺项","Export Excel: check missing data","Izvoz u Excel: provera podataka"],
 "xlOutAll":["共导出 {n} 个 IP，其中待分配 {p} 个","{n} IPs exported, {p} unassigned","Izvozi se {n} IP adresa, neraspoređeno {p}"],
 "xlOutAnyway":["导出","Export","Izvezi"],
 "xlSwNote":["交换机位置还在核对：{n} 个为空，不影响导出","Switch location still being checked: {n} empty","Lokacija switch-a se proverava: {n} praznih"],
 "xlOutDone":["Excel 已导出","Excel exported","Excel je izvezen"],
 "ckBad":["问题","Problem","Greška"],"ckDup":["重复","Duplicate","Duplikat"],"ckMiss":["缺漏","Missing","Nedostaje"],
 "ckNew":["新增到待分配","New, unassigned","Novo, neraspoređeno"],"ckPool":["待分配","Unassigned","Neraspoređeno"],"ckEdit":["有更新","Updated","Izmenjeno"],"ckGone":["Excel 里没有","Not in Excel","Nije u Excelu"],"ckSame":["无变化","No change","Bez promene"],"ckOk":["正常","OK","U redu"],
 "ckAll":["全部","All","Sve"],"ckIssues":["需要检查","To check","Za proveru"],
 "ckBtn":["数据检查（{n}）","Data check ({n})","Provera podataka ({n})"],"ckTitle":["数据检查","Data check","Provera podataka"],
 "ckHelp":["点上面的分类筛选；点“定位”跳到拓扑里的位置，改好后点“返回清单”继续。","Filter by category; “Locate” jumps to the item on the map, then use “Back to list”.","Filtrirajte po kategoriji; „Prikaži“ otvara mesto na mapi, zatim „Nazad na listu“."],
 "ckFind":["筛选：IP / 名称 / 通道号 / 设备编号","Filter: IP / name / channel / device","Filter: IP / naziv / kanal / uređaj"],"ckAllSrv":["全部服务器","All servers","Svi serveri"],
 "ckState":["状态","Status","Status"],"ckWhere":["Excel 位置","Excel row","Red u Excelu"],"ckPlace":["拓扑位置","On the map","Na mapi"],"ckNote":["说明","Details","Opis"],
 "ckLocate":["定位","Locate","Prikaži"],"ckBack":["返回清单","Back to list","Nazad na listu"],"ckNone":["没有符合条件的数据","Nothing matches","Nema rezultata"],"ckClear":["没有需要检查的数据","Nothing needs checking","Nema podataka za proveru"],
 "ckBadIp":["IP 格式不对，这一行不会导入","Invalid IP; row not imported","Neispravna IP adresa; red se ne uvozi"],"ckBadSrv":["服务器地址格式不对：{v}","Invalid server: {v}","Neispravan server: {v}"],"ckBadCh":["通道号不对：{v}","Invalid channel: {v}","Neispravan kanal: {v}"],
 "ckSrvFix":["服务器写的是 {v}，已按分页名改正","Server was {v}; corrected to the sheet name","Server je bio {v}; ispravljeno prema nazivu lista"],"ckLoc":["同一设备的交换机位置不一致，没有写入","Different switch locations for one device; not saved","Različite lokacije za isti uređaj; nije sačuvano"],
 "ckDupRow":["Excel 里 IP 重复：{v}；只采用第一行","IP repeated in Excel: {v}; first row used","IP se ponavlja u Excelu: {v}; koristi se prvi red"],"ckDupCh":["通道号重复，同号的 IP：{v}","Same channel as {v}","Isti kanal kao {v}"],"ckDupMap":["拓扑里出现 {n} 次：{v}，等你复核","On the map {n} times: {v}","Na mapi {n} puta: {v}"],
 "ckAdded":["补上 {v}","Adds {v}","Dodaje: {v}"],"ckMissing":["缺 {v}","Missing {v}","Nedostaje {v}"],"ckRow":["{s} 第 {n} 行","{s}, row {n}","{s}, red {n}"],
 "saveFailed":["没有保存成功","Not saved","Nije sačuvano"]
});
const camSeedSrv=[]; // 服务器地址从数据里来
const camSeedType={'SDZ-INOX':'DH-SDZW2030U-SL','IPC-BELA':'DH-IPC-HFW3449T1-AS-PV-PRO','PTZ-ROTIRAJUCA':'DH-SD8A440WA-HNF','HIKVISION':'DS-2CD2T43G2-2I'};
const camKeys=['chNo','srv','camType','camModel'];
const camTxt=v=>String(v??'').replace(/[\u00a0\s]+/g,' ').trim();
const ipNum=s=>ipOK(s)?s.split('.').reduce((a,x)=>a*256+Number(x),0):Infinity;
const camNodes=()=>data.filter(n=>n.ip);
const camNamed=n=>!!camTxt(label(n))&&camTxt(label(n))!==n.ip;
const camUniq=(base,key,nodes=data)=>[...new Set([...base,...nodes.map(n=>n[key]).filter(Boolean)])];
const camServers=()=>camUniq(camSeedSrv,'srv').sort((a,b)=>ipNum(a)-ipNum(b));
const camTypes=()=>camUniq(Object.keys(camSeedType),'camType').sort();
const camModels=()=>camUniq(Object.values(camSeedType),'camModel').sort();
function camUsualModel(type){
 const c=new Map();for(const n of data)if(n.camType===type&&n.camModel)c.set(n.camModel,(c.get(n.camModel)||0)+1);
 return [...c].sort((a,b)=>b[1]-a[1])[0]?.[0]||camSeedType[type]||'';
}
// 同一服务器已用的通道；extra 是同一窗口里还没保存的行
function camUsed(srv,ip,extra=[]){
 const used=new Map();
 for(const n of data)for(const h of [n,n.xlHold])if(h&&h.srv===srv&&h.chNo&&n.ip!==ip)used.set(h.chNo,n.ip+' '+label(n));
 for(const x of extra)if(x.srv===srv&&x.chNo&&!used.has(x.chNo))used.set(x.chNo,x.ip||'…');
 return used;
}
const camNext=used=>Math.max(0,...used.keys())+1;
// 名称比对：忽略空格、标点、大小写和塞语符号
const camFold=v=>camTxt(v).replace(/[đĐ]/g,'dj').normalize('NFKD').replace(/[^\p{L}\p{N}]/gu,'').toLowerCase();
const camSameName=(n,name)=>{const v=camFold(name);return v?[n.name,n.en,n.sr,n.sourceName,n.xlName].some(x=>camFold(x)===v):!camNamed(n)};
const camParseCh=v=>{v=camTxt(v);if(!v)return null;return /^\d{1,5}$/.test(v)&&Number(v)>0?Number(v):NaN};
const camDevice=n=>n&&!n.pool?uxDevice(n):null;
// 保存前统一处理：拓扑里已经有的 IP 从“待分配”移除，并补上缺的信息
window.camAbsorb=nodes=>{
 const pool=nodes.filter(n=>n.pool);if(!pool.length)return nodes;
 const live=new Set(nodes.filter(n=>n.ip&&!n.pool).map(n=>n.ip)),hit=new Map(pool.filter(n=>live.has(n.ip)).map(n=>[n.ip,n]));
 if(!hit.size)return nodes;
 return nodes.filter(n=>!(n.pool&&hit.has(n.ip))).map(n=>{
  const p=hit.get(n.ip);if(!p)return n;
  const m={...n};for(const k of camKeys)if(!m[k]&&p[k])m[k]=p[k];
  if(camTxt(m.name)===m.ip&&camTxt(p.name)!==p.ip){m.name=p.name;delete m.nameReview}
  return m;
 });
};
function camCommit(next,msg,text){
 try{validate(next)}catch{notifyAction(false,'saveFailed');return false}
 const pk=document.activeElement?.dataset?.pk;
 if(save(next,'saved')){render();if(pk)[...document.querySelectorAll('#detail [data-pk]')].find(x=>x.dataset.pk===pk)?.focus();notifyAction(true,msg,text||'');return true}
 notifyAction(false,'saveFailed',t(status));return false;
}
// 通道信息跟着 IP 走：同一个 IP 出现在多处时一起改
function camPatch(id,fields){
 const n=indexes().map.get(id);if(!n)return;
 camCommit(data.map(x=>{if(x.ip!==n.ip)return x;const m={...x};for(const [k,v] of Object.entries(fields))if(v)m[k]=v;else delete m[k];if(m.srv&&m.chNo)delete m.xlHold;return m}),'camSaved',n.ip);
}
function camSelect(values,current,key,onPick){
 const s=el('select');s.dataset.pk=key;s.append(new Option(t('camPick'),''));
 for(const v of camUniq(values,'',[]).concat(current&&!values.includes(current)?[current]:[]))s.append(new Option(v,v));
 s.append(new Option(t('camOther'),'+'));s.value=current||'';
 let last=s.value;
 s.onchange=()=>{
  if(s.value==='+'){
   const isSrv=key.startsWith('cam-srv'),v=camTxt(prompt(t(isSrv?'camAskSrv':'camAskText'))||'');
   if(!v||isSrv&&!ipOK(v)){s.value=last;if(v)notifyAction(false,'camBadSrv');return}
   if(![...s.options].some(o=>o.value===v))s.insertBefore(new Option(v,v),s.lastChild);s.value=v;
  }
  last=s.value;onPick(s.value);
 };
 s.setValue=v=>{if(v&&![...s.options].some(o=>o.value===v))s.insertBefore(new Option(v,v),s.lastChild);s.value=v||'';last=s.value};
 return s;
}
function camLine(caption,control,missing){
 const w=el('div');w.className='cam-line';const l=el('label',caption);w.append(l,control);
 if(missing)l.append(Object.assign(el('em',t('camTodo')),{className:'cam-todo'}));return w;
}
// 名称统一成表里的完整名称；旧名称的翻译也去掉，否则图上会显示成“新名称 / 旧名称”
function camSetName(m,name){m.name=name;m.en='';if('sr' in m)m.sr='';delete m.sourceName;delete m.nameReview;delete m.xlName;return m}
// 名称和 Excel 对不上的 IP：表里的信息先放在 xlHold，用户核对后再填入
function camAdopt(ip){
 camCommit(data.map(x=>{if(x.ip!==ip||!x.xlHold)return x;const {xlHold:h,...m}=x;for(const k of camKeys)if(h[k])m[k]=h[k];
  if(h.name)camSetName(m,h.name);return m}),'camSaved',ip);
}
function camHeldBox(n){
 const h=n.xlHold,g=el('div');g.className='cam-held';g.append(el('b',t('heldHead')),el('span',h.name||'—'),el('span',[h.srv,h.chNo&&t('camCh')+' '+h.chNo,h.camType,h.camModel].filter(Boolean).join(' · ')),button(t('heldUse'),()=>{if(!uxBusy()&&!window.mbGuard())setTimeout(()=>camAdopt(n.ip),0)}));return g;
}
// 同一个 IP 在图上有几处时，放在一起比较
const camPlaceName=n=>{const d=camDevice(n),g=indexes().map.get(n.parent);return (d?.code||'—')+(g&&g!==d&&!g.ip?' · '+label(g).replace(/[:：]\s*$/,''):'')};
function camPlaces(n){
 const at=data.filter(x=>x.ip===n.ip&&!x.pool);if(at.length<2)return null;
 const g=el('div');g.className='cam-places';g.append(el('b',uxFill(t('placesHead'),{n:at.length})));
 for(const x of at){
  const r=el('div'),w=el('div'),now=x.id===n.id;r.className='cam-place'+(now?' on':'');
  w.append(el('strong',camPlaceName(x)),el('span',camNamed(x)?label(x):t('placeNoName')));
  const go=button(now?t('placeNow'):t('placeGo'),()=>{if(!uxBusy()&&!window.mbGuard())camGo(x.id)});go.disabled=now;
  r.append(w,go,button(t('placeDel'),()=>camPlaceDel(x.id),'danger'));g.append(r);
 }
 return g;
}
function camGo(id){window.multiClearOnClick?.();const n=indexes().map.get(id);locate(id,!n?.pool);if(window.viewFocus)viewFocus();else document.querySelector('#detail .cam-box')?.scrollIntoView({block:'nearest'})}
function camPlaceDel(id){
 if(uxBusy()||window.mbGuard())return;
 const n=indexes().map.get(id),rest=n?data.filter(x=>x.ip===n.ip&&!x.pool&&x.id!==id):[];if(!rest.length)return;
 if(!window.confirm(uxFill(t('placeAsk'),{dev:camPlaceName(n),ip:n.ip,n:rest.length}))){notifyAction(null,'cancelled');return}
 if(!save(data.filter(x=>x.id!==id).map(x=>x.below===id?{...x,below:n.below??null}:x),'deleted')){notifyAction(false,'delFail',t(status));return}
 camGo(selected!==id&&rest.some(x=>x.id===selected)?selected:rest[0].id);notifyAction(true,'placeDone',camPlaceName(n)+' · '+n.ip);
}
// 选中一个已有 IP 时的信息框
function camDetail(n){
 const box=el('div');box.className='cam-box';box.dataset.cam=n.id;
 const dev=camDevice(n),used=n.srv?camUsed(n.srv,n.ip):new Map(),places=camPlaces(n);
 if(places)box.append(places);
 box.append(camLine('IP',el('span',n.ip)),camLine(t('name'),el('span',camNamed(n)?label(n):'—'),!camNamed(n)));
 if(n.xlHold)box.append(camHeldBox(n));
 const later=fn=>setTimeout(fn,0); // 等焦点先移走，再重画面板
 const setCh=raw=>{
  const v=camParseCh(raw);
  if(Number.isNaN(v)){notifyAction(false,'camBadCh');ch.value=n.chNo||'';return}
  if(v===(n.chNo||null))return;
  if(v&&!n.srv){notifyAction(false,'camNeedSrv');ch.value='';return}
  if(v&&used.has(v)){notifyAction(false,'camTaken',uxFill(t('camTaken'),{srv:n.srv,ch:v,who:used.get(v)}));ch.value=n.chNo||'';return}
  later(()=>camPatch(n.id,{chNo:v}));
 };
 const ch=pnlInput(n.chNo?String(n.chNo):'',n.srv?String(camNext(used)):'',setCh,'cam-ch:'+n.id);ch.inputMode='numeric';
 const srv=camSelect(camServers(),n.srv,'cam-srv:'+n.id,v=>{
  const clash=v&&n.chNo&&camUsed(v,n.ip).has(n.chNo),old=n.chNo;
  camPatch(n.id,clash||!v?{srv:v,chNo:null}:{srv:v});
  if(clash)notifyAction(false,'camChCleared',uxFill(t('camChCleared'),{ch:old}));
 });
 const type=camSelect(camTypes(),n.camType,'cam-type:'+n.id,v=>camPatch(n.id,{camType:v,...(!n.camModel||n.camModel===camUsualModel(n.camType)?{camModel:camUsualModel(v)}:{})}));
 const model=camSelect(camModels(),n.camModel,'cam-model:'+n.id,v=>camPatch(n.id,{camModel:v}));
 box.append(camLine(t('camSrv'),srv,!n.srv),camLine(t('camCh'),ch,!n.chNo));
 box.append(camLine(t('camType'),type,!n.camType),camLine(t('camModel'),model,!n.camModel));
 const own=dev||n;
 box.append(camLine(t('camSw'),pnlInput(own.swLoc||'',t('camSwPh'),v=>later(()=>camCommit(data.map(x=>{if(x.id!==own.id)return x;const m={...x};if(v)m.swLoc=v;else delete m.swLoc;return m}),'camSaved',dev?.code||n.ip)),'cam-sw:'+own.id)));
 return box;
}
window.camShow=(row,n)=>{document.querySelector('#detail .cam-box[data-cam]')?.remove();if(n?.ip)row.after(camDetail(n))};
// 新增 IP 时的信息栏：通道号自动建议，可以当场改
function camForm(getIp,getExtra=()=>[]){
 const box=el('div');box.className='cam-box cam-new';
 let touched=false,srv,ch,type,model;const chips=el('div'),warn=el('small');warn.className='cam-warn';
 const remember=(k,v)=>{try{localStorage.setItem('topology.cam.'+k,v)}catch{}},last=k=>{try{return localStorage.getItem('topology.cam.'+k)||''}catch{return ''}};
 const used=()=>camUsed(srv.value,getIp(),getExtra());
 function check(){
  const v=camParseCh(ch.value),u=used();
  warn.textContent=Number.isNaN(v)?t('camBadCh'):v&&!srv.value?t('camNeedSrv'):v&&u.has(v)?uxFill(t('camTaken'),{srv:srv.value,ch:v,who:u.get(v)}):'';
  return !warn.textContent;
 }
 function refresh(){
  if(srv.value&&!touched)ch.value=camNext(used());else if(!srv.value&&!touched)ch.value='';
  check();
 }
 srv=camSelect(camServers(),last('srv'),'cam-srv-new',refresh);
 ch=el('input');ch.inputMode='numeric';ch.autocomplete='off';ch.dataset.pk='cam-ch-new';ch.oninput=()=>{touched=true;check()};ch.onchange=()=>{if(!ch.value.trim()){touched=false;refresh()}};
 type=camSelect(camTypes(),last('type'),'cam-type-new',v=>model.setValue(camUsualModel(v)));
 model=camSelect(camModels(),camUsualModel(last('type')),'cam-model-new',()=>{});
 box.append(camLine(t('camSrv'),srv),camLine(t('camCh'),ch),chips,warn,camLine(t('camType'),type),camLine(t('camModel'),model));
 refresh();
 return {box,ch,refresh,check,
  prefill(p){touched=!!p.chNo;srv.setValue(p.srv);ch.value=p.chNo||'';type.setValue(p.camType);model.setValue(p.camModel);refresh()},
  value(){const o={};const c=camParseCh(ch.value);if(srv.value){o.srv=srv.value;if(c)o.chNo=c}if(type.value)o.camType=type.value;if(model.value)o.camModel=model.value;return o},
  done(){remember('srv',srv.value);remember('type',type.value)}};
}
window.camForm=camForm;
window.camPoolOf=ip=>data.find(n=>n.pool&&n.ip===ip);
// 待分配的 IP 被选中（例如搜索到）时的面板
const camPrevPanel=window.renderPanel;
window.renderPanel=(n,detail,map,groups)=>{
 camSync();
 if(!n?.pool||multi.size||window.mbPreviewing){camPrevPanel(n,detail,map,groups);return}
 pnlSync();const w=el('div');w.className='pnl';const title=el('div',label(n));title.className='pnl-title';
 w.append(el('small',t('camPoolNode')),title,pnlField(t('pnlName'),pnlInput(camNamed(n)?label(n):'',t('inlineNamePh'),v=>{if(v)pnlPatch(n.id,{name:v},'renamed',v)},'name:'+n.id)),camDetail(n),pnlBtn('',()=>camPoolOpen([n.id]),'primary',t('camAssign')+'…'));
 detail.replaceChildren(w);
};
// ---- 顶部按钮 ----
const camBar=el('span');camBar.id='camBar';
const camFile=el('input');camFile.type='file';camFile.accept='.xlsx';camFile.hidden=true;camFile.id='camFile';
const camIn=$('xlImport'),camOut=$('xlExport'),camPoolBtn=button('',()=>camPoolOpen()),ckBtn=button('',()=>ckOpen());ckBtn.id='ckBtn';
camPoolBtn.id='camPoolBtn';camIn.onclick=()=>{if(!uxBusy()&&!window.mbGuard())camFile.click()};camOut.onclick=()=>camExportAsk();
camBar.append(ckBtn,camPoolBtn,camFile);$('ioBtn').after(camBar);
function camSync(){
 const p=data.filter(n=>n.pool).length;camPoolBtn.textContent=uxFill(t('camPool'),{n:p});camPoolBtn.hidden=!p;ckBtn.textContent=uxFill(t('ckBtn'),{n:ckData().filter(ckWorst).length});ckBack.textContent=t('ckBack');ckBack.hidden=!ckReturn;ckNavSync();
 ckBtn.disabled=camIn.disabled=camOut.disabled=camPoolBtn.disabled=projectWriting||photoBusy;
}
const camDlg=el('dialog');camDlg.id='camDialog';document.body.append(camDlg);
// ---- 待分配 ----
function camPoolOpen(pre=[]){
 if(uxBusy()||window.mbGuard())return;
 const pick=new Set(pre);let q='';
 const search=el('input'),list=el('div'),all=el('input'),count=el('b');search.type='search';search.placeholder=t('camPoolFilter');all.type='checkbox';list.className='cam-pool';
 const dev=pickList(mbDeviceItems(new Set()).filter(i=>i.value),t('mbSearchDev'));
 const pool=()=>data.filter(n=>n.pool).sort((a,b)=>ipNum(a.srv||'')-ipNum(b.srv||'')||(a.chNo||1e9)-(b.chNo||1e9));
 const ranked=()=>fzRank(pool(),n=>[n.ip,label(n),n.srv],q);
 const shown=()=>ranked().filter(r=>!r.weak).map(r=>r.it); // 全选只管这些，词中间碰巧含有的要自己勾
const picked=el('div'),rows=el('div');picked.className='cam-picked';rows.className='cam-rows';list.append(picked,rows);
 const clear=button(t('camClear'),()=>{pick.clear();draw()});clear.className='cam-clear';
 const tick=()=>{count.textContent=uxFill(t('camPicked'),{n:pick.size});clear.style.visibility=pick.size?'':'hidden';const s=shown();all.checked=!!s.length&&s.every(n=>pick.has(n.id));all.indeterminate=!all.checked&&s.some(n=>pick.has(n.id))};
 // 勾选过的换了筛选词也留在最上面，免得看不见的一起分配出去；一个一个勾的时候行不移动，换筛选词、全选、清空时才重新排
 function draw(){
  const tk=fzTokens(q),line=n=>{const r=el('label'),c=el('input'),ip=el('span'),name=el('span'),srv=el('small');c.type='checkbox';c.checked=pick.has(n.id);r.classList.toggle('on',c.checked);
   c.onchange=()=>{c.checked?pick.add(n.id):pick.delete(n.id);r.classList.toggle('on',c.checked);tick()};
   ip.append(fzMark(n.ip,tk));name.append(camNamed(n)?fzMark(label(n),tk):'（'+t('xlNoName')+'）');srv.append(fzMark(n.srv||'—',tk),' · '+(n.chNo||'—'));
   r.append(c,ip,name,srv,el('small',n.camType||'—'));return r};
  const note=(key,cls)=>Object.assign(el('p',t(key)),{className:cls}),mine=pool().filter(n=>pick.has(n.id)),found=ranked(),rest=found.filter(r=>!pick.has(r.it.id)),weak=rest.findIndex(r=>r.weak);
  picked.hidden=!mine.length;picked.replaceChildren(...(mine.length?[note('camPickedHead','cam-head'),...mine.map(line)]:[]));
  rows.replaceChildren(...(rest.length?rest.map(r=>line(r.it)):[note(found.length?'camAllPicked':'camPoolNone','')]));if(weak>=0)rows.children[weak].before(note('fzWeak','cam-weak'));
  rows.scrollTop=0;tick();
 }
 // 筛选框清空 = 重新来，勾选的一起取消（用户 2026-12-26）；只是改筛选词时保留
 search.oninput=()=>{const had=q.trim();q=search.value;if(had&&!q.trim())pick.clear();draw()};
 all.onchange=()=>{for(const n of shown())all.checked?pick.add(n.id):pick.delete(n.id);draw()};
 // 分配前列出是哪些 IP、分到哪台，确认了才保存
 const main=el('div'),ask=el('div');main.className=ask.className='cam-step';ask.hidden=true;
 const step=confirming=>{main.hidden=confirming;ask.hidden=!confirming};
 function assign(){
  const target=indexes().map.get(dev.value),n=pick.size;let loc=target.swLoc;
  let next=data.map(x=>{if(!pick.has(x.id))return x;const m={...x,parent:target.id};delete m.pool;if(m.swLoc){loc||=m.swLoc;delete m.swLoc}return m});
  if(loc!==target.swLoc)next=next.map(x=>x.id===target.id?{...x,swLoc:loc}:x);
  if(save(next,'saved')){selected=target.id;pick.clear();render();notifyAction(true,'camAssigned',uxFill(t('camAssigned'),{n,dev:target.code}));if(data.some(x=>x.pool)){step(false);draw()}else camDlg.close();if(boundsByNode.has(target.id))applyView(boundsByNode.get(target.id))}
  else notifyAction(false,'saveFailed',t(status));
 }
 const go=button(t('camAssign'),()=>{
  if(!pick.size){notifyAction(false,'camTick');return}if(!dev.value){notifyAction(false,'camNoDev');return}
  const target=indexes().map.get(dev.value),mine=pool().filter(n=>pick.has(n.id)),box=el('div'),foot=el('footer'),yes=button(t('camAskYes'),assign,'primary');box.className='cam-pool cam-asked';
  const area=moveIndex(data).area(target.id);
  box.append(...mine.map(n=>{const r=el('div');r.append(el('span',n.ip),el('span',camNamed(n)?label(n):'（'+t('xlNoName')+'）'),el('small',(n.srv||'—')+' · '+(n.chNo||'—')));return r}));
  foot.append(yes,button(t('camAskBack'),()=>step(false)));
  ask.replaceChildren(el('h2',uxFill(t('camAskTitle'),{n:mine.length})),Object.assign(el('p',target.code+' · '+label(target)+(area?'　〔'+areaTitle(area.area,area.areaEn,area.areaSr)+'〕':'')),{className:'cam-to'}),box,foot);step(true);yes.focus();
 },'primary');
 const head=el('div'),allBox=el('label');head.className='cam-all';allBox.append(all,document.createTextNode(t('camAll')));head.append(allBox,count,clear);
 const foot=el('footer');foot.append(dev,go,button(t('camClose'),()=>camDlg.close()));
 main.append(el('h2',t('camPoolTitle')),el('p',t('camPoolHelp')),search,head,list,foot);
 camDlg.className='';camDlg.replaceChildren(main,ask);draw();camDlg.showModal();
}
// ---- 读 xlsx（只用浏览器自带功能，不联网）----
async function camUnzip(buf){
 const v=new DataView(buf),u=new Uint8Array(buf),dec=new TextDecoder();let e=buf.byteLength-22;
 while(e>=0&&v.getUint32(e,true)!==0x06054b50)e--;if(e<0)throw Error('zip');
 const files=new Map();let p=v.getUint32(e+16,true);
 for(let i=v.getUint16(e+10,true);i>0;i--){
  if(v.getUint32(p,true)!==0x02014b50)throw Error('zip');
  const nl=v.getUint16(p+28,true),name=dec.decode(u.subarray(p+46,p+46+nl)).replace(/\\/g,'/');
  files.set(name,{method:v.getUint16(p+10,true),size:v.getUint32(p+20,true),at:v.getUint32(p+42,true)});
  p+=46+nl+v.getUint16(p+30,true)+v.getUint16(p+32,true);
 }
 return async name=>{
  const f=files.get(name);if(!f)return null;const s=f.at+30+v.getUint16(f.at+26,true)+v.getUint16(f.at+28,true),raw=u.subarray(s,s+f.size);
  if(f.method===0)return dec.decode(raw);if(f.method!==8)throw Error('zip');
  return new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
 };
}
async function camReadXlsx(buf){
 const read=await camUnzip(buf),xml=async p=>{const s=await read(p);if(s===null)return null;const d=new DOMParser().parseFromString(s,'application/xml');if(d.getElementsByTagName('parsererror').length)throw Error('xml');return d};
 const tags=(d,n)=>[...d.getElementsByTagNameNS('*',n)];
 const wb=await xml('xl/workbook.xml'),rel=await xml('xl/_rels/workbook.xml.rels');if(!wb||!rel)throw Error('xlsx');
 const text=x=>tags(x,'t').filter(k=>k.parentNode.localName!=='rPh').map(k=>k.textContent).join('');
 const ss=await xml('xl/sharedStrings.xml'),shared=ss?tags(ss,'si').map(text):[];
 const target=new Map(tags(rel,'Relationship').map(r=>[r.getAttribute('Id'),r.getAttribute('Target')])),out=[];
 for(const s of tags(wb,'sheet')){
  const id=s.getAttributeNS('http://schemas.openxmlformats.org/officeDocument/2006/relationships','id')||s.getAttribute('r:id'),to=target.get(id);if(!to)continue;
  const d=await xml(to.startsWith('/')?to.slice(1):'xl/'+to);if(!d)continue;
  const rows=[];
  for(const [i,r] of tags(d,'row').entries()){
   const cells=[];let at=0;
   for(const c of tags(r,'c')){
    const ref=/^[A-Z]+/.exec(c.getAttribute('r')||'')?.[0];if(ref)at=[...ref].reduce((a,x)=>a*26+x.charCodeAt(0)-64,0)-1;
    const type=c.getAttribute('t'),raw=tags(c,'v')[0]?.textContent??'';
    cells[at++]=camTxt(type==='s'?shared[Number(raw)]:type==='inlineStr'?text(c):raw);
   }
   rows.push({no:Number(r.getAttribute('r'))||i+1,cells});
  }
  out.push({name:s.getAttribute('name'),rows});
 }
 return out;
}
const camHead={chNo:['redni broj','通道号'],srv:['server','服务器','服务器地址'],ip:['ip adresa kamere','ip','ip 地址'],name:['naziv kamere','名称'],camType:['tip kamere','摄像头类型'],camModel:['tip kamere new','具体型号'],swLoc:['lokacija switch-a','交换机位置']};
// 三种要检查的情况：bad 问题（红）、dup 重复（紫）、miss 缺漏（黄）；其余只用普通文字标签
const ckKinds=['bad','held','dup','miss','new','pool','edit','gone','same','ok'],ckCap={held:'heldTag',bad:'ckBad',dup:'ckDup',miss:'ckMiss',new:'ckNew',pool:'ckPool',edit:'ckEdit',gone:'ckGone',same:'ckSame',ok:'ckOk'};
const ckFields={srv:'camSrv',chNo:'camCh',name:'name',camType:'camType',camModel:'camModel'};
const ckTag=(r,kind,field,note)=>{r.tags.push({kind,field,note})};
function ckMissing(r){const m=Object.keys(ckFields).filter(k=>!r[k]&&!r.tags.some(x=>x.kind==='bad'&&x.field===k));for(const k of m)ckTag(r,'miss',k);if(m.length)r.tags.at(-1).note=uxFill(t('ckMissing'),{v:m.map(k=>t(ckFields[k])).join('、')})}
function ckChannels(rows){
 const by=new Map();for(const r of rows)if(r.srv&&r.chNo&&ipOK(r.ip)){const k=r.srv+'/'+r.chNo;(by.get(k)||by.set(k,[]).get(k)).push(r)}
 for(const g of by.values())if(new Set(g.map(r=>r.ip)).size>1)for(const r of g)ckTag(r,'dup','chNo',uxFill(t('ckDupCh'),{v:[...new Set(g.map(x=>x.ip))].filter(x=>x!==r.ip).join('、')}));
}
const ckCodes=nodes=>nodes.map(n=>camDevice(n)?.code||t('ckPool')).join('、');
function camParse(sheets){
 const rows=[],skipped=[],seen=new Map();let used=0;
 for(const s of sheets){
  let col=null,h=-1;
  for(let i=0;i<Math.min(6,s.rows.length)&&!col;i++){const low=Array.from(s.rows[i].cells,c=>(c||'').toLowerCase()),m={};for(const [k,names] of Object.entries(camHead)){const at=low.findIndex(c=>names.includes(c));if(at>=0)m[k]=at}if(m.ip!==undefined&&m.srv!==undefined){col=m;h=i}}
  if(!col){skipped.push(s.name);continue}used++;
  const sheetIp=ipOK(camTxt(s.name))?camTxt(s.name):'';
  for(const x of s.rows.slice(h+1)){
   const g=k=>col[k]===undefined?'':x.cells[col[k]]||'';if(!Object.keys(camHead).some(g))continue;
   const r={where:uxFill(t('ckRow'),{s:s.name,n:x.no}),tags:[],ip:g('ip'),srv:g('srv'),name:g('name'),camType:g('camType'),camModel:g('camModel'),swLoc:g('swLoc')};rows.push(r);
   if(sheetIp&&r.srv!==sheetIp){if(r.srv)ckTag(r,'bad','srv',uxFill(t('ckSrvFix'),{v:r.srv}));r.srv=sheetIp}
   if(r.srv&&!ipOK(r.srv)){ckTag(r,'bad','srv',uxFill(t('ckBadSrv'),{v:r.srv}));r.srv=''}
   r.chNo=camParseCh(g('chNo'));if(Number.isNaN(r.chNo)){ckTag(r,'bad','chNo',uxFill(t('ckBadCh'),{v:g('chNo')}));r.chNo=null}
   if(!ipOK(r.ip)){ckTag(r,'bad','ip',t('ckBadIp'));r.skip=true}
   else if(seen.has(r.ip)){r.skip=true;seen.get(r.ip).push(r)}else seen.set(r.ip,[r]);
   ckMissing(r);
  }
 }
 for(const g of seen.values())if(g.length>1)for(const r of g)ckTag(r,'dup','ip',uxFill(t('ckDupRow'),{v:g.map(x=>x.where).join('、')}));
 ckChannels(rows);
 return {rows,skipped,used};
}
function camPlan(source){
 const byIp=new Map();for(const n of data)if(n.ip)(byIp.get(n.ip)||byIp.set(n.ip,[]).get(n.ip)).push(n);
 const rows=source.map(r=>({...r,tags:[...r.tags],nodes:byIp.get(r.ip)||[]})),edits=new Map(),fresh=[],loc=new Map(),cap={srv:'camSrv',chNo:'camCh',camType:'camType',camModel:'camModel'};
 for(const r of rows){
  if(r.skip)continue;const at=r.nodes;
  if(!at.length){const n={id:crypto.randomUUID(),parent:null,pool:true,ip:r.ip,name:r.name||r.ip,en:'',sr:''};for(const k of [...camKeys,'swLoc'])if(r[k])n[k]=r[k];fresh.push(n);ckTag(r,'new','',t('ckNew'));continue}
  if(at.length>1)ckTag(r,'dup','ip',uxFill(t('ckDupMap'),{n:at.length,v:ckCodes(at)}));
  const changes=[],added=[];
  for(const n of at){
   if(!n.pool&&!camSameName(n,r.name)&&((at.length<2&&r.name)||camKeys.some(k=>r[k]&&n[k]!==r[k]))){
    const h={};for(const k of ['name',...camKeys])if(r[k])h[k]=r[k];
    if(camKeys.some(k=>h[k])||h.name){if(!r.tags.some(x=>x.kind==='held'))ckTag(r,'held','name',uxFill(t('heldNote'),{v:r.name||'—'}));if(JSON.stringify(n.xlHold)!==JSON.stringify(h))edits.set(n.id,{...n,xlHold:h})}
    continue;
   }
   const m={...n};delete m.xlHold;
   for(const k of camKeys)if(r[k]&&n[k]!==r[k]){if(n===at[0]){if(n[k])changes.push(t(cap[k])+' '+n[k]+' → '+r[k]);else added.push(t(cap[k]))}m[k]=r[k]}
   if(r.name&&camTxt(label(n))!==r.name){changes.push(t('name')+' '+label(n)+' → '+r.name);camSetName(m,r.name)}
   if(r.swLoc){const d=camDevice(n)||n,e=loc.get(d.id)||loc.set(d.id,{set:new Set(),rows:[]}).get(d.id);e.set.add(r.swLoc);if(!e.rows.includes(r))e.rows.push(r)}
   if(JSON.stringify(m)!==JSON.stringify(n))edits.set(n.id,m);
  }
  if(added.length)changes.unshift(uxFill(t('ckAdded'),{v:added.join('、')}));
  if(changes.length)ckTag(r,'edit','',changes.join('；'));
 }
 for(const [id,{set,rows:rs}] of loc){
  if(set.size>1){for(const r of rs)ckTag(r,'bad','swLoc',t('ckLoc'));continue}
  const n=edits.get(id)||indexes().map.get(id),v=[...set][0];if(n.swLoc!==v){edits.set(id,{...n,swLoc:v});for(const r of rs)ckTag(r,'edit','',t('camSw')+' '+v)}
 }
 for(const r of rows)if(!r.skip&&!r.tags.some(x=>['edit','new','held'].includes(x.kind)))ckTag(r,'same','','');
 const inFile=new Set(rows.map(r=>r.ip));
 for(const [ip,at] of byIp)if(!inFile.has(ip)){const r=ckFromNodes(ip,at);r.tags=[];ckTag(r,'gone','',t('xlMissing'));rows.push(r)}
 return {next:data.map(n=>edits.get(n.id)||n).concat(fresh),changed:edits.size>0||fresh.length>0,rows};
}
function ckFromNodes(ip,nodes){
 const held=nodes.map(n=>n.xlHold).find(Boolean),pick=k=>nodes.map(n=>n[k]).find(Boolean)||held?.[k]||'',named=nodes.find(camNamed);
 return {ip,nodes,held,tags:[],where:'',srv:pick('srv'),chNo:pick('chNo')||null,name:pick('xlName')||held?.name||(named?camTxt(label(named)):''),camType:pick('camType'),camModel:pick('camModel'),swLoc:nodes.map(n=>(camDevice(n)||n).swLoc).find(Boolean)||'',pool:nodes.every(n=>n.pool)};
}
// 现有数据的检查结果；同一份数据只算一次
let ckCache={};
function ckData(){
 if(ckCache.data===data&&ckCache.lang===lang)return ckCache.rows;
 const by=new Map();for(const n of data)if(n.ip)(by.get(n.ip)||by.set(n.ip,[]).get(n.ip)).push(n);
 const rows=[...by].map(([ip,nodes])=>ckFromNodes(ip,nodes));
 for(const r of rows){if(r.nodes.length>1)ckTag(r,'dup','ip',uxFill(t('ckDupMap'),{n:r.nodes.length,v:ckCodes(r.nodes)}));if(r.held)ckTag(r,'held','name',uxFill(t('heldNote'),{v:r.held.name||'—'}));ckMissing(r)}
 ckChannels(rows);
 for(const r of rows){if(r.pool)ckTag(r,'pool','',t('ckPool'));else if(!r.tags.length)ckTag(r,'ok','','')}
 rows.sort((a,b)=>ipNum(a.srv)-ipNum(b.srv)||(a.chNo||1e9)-(b.chNo||1e9)||ipNum(a.ip)-ipNum(b.ip));
 ckCache={data,lang,rows,byIp:new Map(rows.map(r=>[r.ip,r]))};return rows;
}
const ckWorst=r=>['bad','held','dup','miss'].find(k=>r.tags.some(x=>x.kind===k))||'';
window.camMark=(row,n)=>{ckData();const r=ckCache.byIp.get(n.ip),k=r&&ckWorst(r);if(k){row.classList.add('ck-'+k);row.title=r.tags.map(x=>x.note).filter(Boolean).join('；')}};
// 带颜色、可筛选、可定位的清单；导入、检查、导出共用
function ckTable(getRows,view,reopen){
 const box=el('div'),chips=el('div'),tools=el('div'),find=el('input'),srv=el('select'),wrap=el('div');box.className='ck';chips.className='ck-chips';tools.className='ck-tools';wrap.className='ck-wrap';
 find.type='search';find.placeholder=t('ckFind');find.value=view.q||'';tools.append(find,srv);box.append(chips,tools,wrap);
 function draw(){
  const rows=getRows(),has=(r,k)=>k==='all'||(k==='issue'?!!ckWorst(r):r.tags.some(x=>x.kind===k)),issues=rows.filter(ckWorst).length;
  const kinds=['all',...(issues?['issue']:[]),...ckKinds.filter(k=>rows.some(r=>has(r,k)))];if(!kinds.includes(view.kind))view.kind='all';
  chips.replaceChildren(...kinds.map(k=>{const b=button((k==='all'?t('ckAll'):k==='issue'?t('ckIssues'):t(ckCap[k]))+' '+rows.filter(r=>has(r,k)).length,()=>{view.kind=k;draw()},'ck-chip ck-'+k+(view.kind===k?' on':''));b.setAttribute('aria-pressed',view.kind===k);return b}));
  const servers=[...new Set(rows.map(r=>r.srv).filter(Boolean))].sort((a,b)=>ipNum(a)-ipNum(b));srv.replaceChildren(new Option(t('ckAllSrv'),''),...servers.map(x=>new Option(x,x)));srv.value=servers.includes(view.srv)?view.srv:'';
  const q=fzTokens(view.q),shown=fzRank(rows.filter(r=>has(r,view.kind)&&(!srv.value||r.srv===srv.value)),r=>[r.ip,r.name,r.chNo,...r.nodes.map(n=>camDevice(n)?.code||t('ckPool')),...r.nodes.map(label)],q).map(r=>r.it);
  const table=el('table'),head=el('tr'),excel=rows.some(r=>r.where);table.className='ck-table';
  for(const k of ['ckState',...(excel?['ckWhere']:[]),'camCh','camSrv','ip','name','camType','camModel','ckPlace','ckNote'])head.append(el('th',t(k)));
  const th=el('thead'),tb=el('tbody');th.append(head);
  for(const r of shown){
   const tr=el('tr'),state=el('td'),worst=ckWorst(r);if(worst)tr.className='ck-'+worst;
   for(const k of [...new Set(r.tags.map(x=>x.kind))]){const b=el('span',t(ckCap[k]));b.className='ck-tag ck-'+k;state.append(b)}tr.append(state);if(excel)tr.append(el('td',r.where||'—'));
   for(const k of ['chNo','srv','ip','name','camType','camModel']){const td=el('td'),mark=['bad','held','dup','miss'].find(x=>r.tags.some(y=>y.kind===x&&y.field===k));td.append(['chNo','ip','name'].includes(k)?fzMark(r[k]||'—',q):String(r[k]||'—'));if(mark)td.className='ck-cell ck-'+mark;tr.append(td)}
   const place=el('td');for(const n of r.nodes)place.append(button((camDevice(n)?.code||t('ckPool'))+' · '+t('ckLocate'),()=>ckLocate(n.id,reopen,{ips:shown.map(x=>x.ip),at:shown.indexOf(r),open:['issue','bad','held','dup','miss'].includes(view.kind)}),'ck-go'));if(!r.nodes.length)place.textContent='—';
   tr.append(place,el('td',r.tags.map(x=>x.note).filter(Boolean).join('；')||'—'));tb.append(tr);
  }
  table.append(th,tb);wrap.replaceChildren(shown.length?table:el('p',t(rows.length?'ckNone':'ckClear')));
 }
 find.oninput=()=>{view.q=find.value;draw()};srv.onchange=()=>{view.srv=srv.value;draw()};draw();return box;
}
let ckReturn=null;
const ckBack=button('',()=>{if(uxBusy()||window.mbGuard())return;const f=ckReturn;ckReturn=null;camSync();f?.()},'primary');ckBack.id='ckBack';ckBack.hidden=true;
// 连着核对：按清单顺序跳到上一条、下一条；已经处理好的跳过
let ckQueue=null;
function ckStep(d){
 if(!ckQueue)return -1;ckData();
 for(let i=ckQueue.at+d;i>=0&&i<ckQueue.ips.length;i+=d){const r=ckCache.byIp.get(ckQueue.ips[i]);if(r&&(!ckQueue.open||ckWorst(r)))return i}return -1;
}
const ckMove=d=>{if(uxBusy()||window.mbGuard())return;const i=ckStep(d);if(i<0)return;ckLocate(ckCache.byIp.get(ckQueue.ips[i]).nodes[0].id,ckReturn,{...ckQueue,at:i})};
const ckNav=el('div'),ckPrev=button('',()=>ckMove(-1)),ckNext=button('',()=>ckMove(1)),ckPos=el('span');ckNav.id='ckNav';ckPrev.id='ckPrev';ckNext.id='ckNext';ckNav.append(ckPrev,ckPos,ckNext,ckBack);document.body.append(ckNav);
function ckNavSync(){
 const on=!!ckReturn&&!!ckQueue;ckNav.hidden=!ckReturn;ckPrev.hidden=ckNext.hidden=ckPos.hidden=!on;if(!on)return;
 ckPrev.textContent='← '+t('ckPrev');ckNext.textContent=t('ckNext')+' →';ckPos.textContent=uxFill(t('ckLeft'),{i:ckQueue.at+1,n:ckQueue.ips.length});ckPrev.disabled=ckStep(-1)<0;ckNext.disabled=ckStep(1)<0;
}

function ckLocate(id,reopen,queue=null){
 camDlg.close();ckReturn=reopen;ckQueue=queue;const n=indexes().map.get(id);camGo(id);notifyAction(true,'nodeSelected',n?label(n):'');
}
function ckOpen(view={kind:'issue'}){
 if(uxBusy()||window.mbGuard())return;ckReturn=null;camSync();
 const foot=el('footer');foot.append(button(t('camClose'),()=>camDlg.close()));camDlg.className='wide';
 camDlg.replaceChildren(el('h2',t('ckTitle')),el('p',t('ckHelp')),ckTable(ckData,view,()=>ckOpen(view)),foot);camDlg.showModal();
}
camFile.onchange=async()=>{
 const f=camFile.files[0];camFile.value='';if(!f)return;
 let parsed;try{parsed=camParse(await camReadXlsx(await f.arrayBuffer()))}catch(e){console.warn(e);notifyAction(false,'xlBadFile');return}
 if(!parsed.used||!parsed.rows.length){notifyAction(false,'xlNoSheet');return}
 try{await HOST.transfer('camera_import')}catch(e){alert(HOST.t('importFailed',{x:e.message}));return}
 camImportOpen(f.name,parsed,{kind:'issue'});
};
function camImportOpen(file,parsed,view){
 if(uxBusy()||window.mbGuard())return;ckReturn=null;camSync();
 const base=data,p=camPlan(parsed.rows),foot=el('footer');
 if(p.changed)foot.append(button(t('xlApply'),()=>{
  if(data!==base){camDlg.close();notifyAction(false,'deviceChanged');return}
  if(save(p.next,'saved')){camDlg.close();render();notifyAction(true,'xlDone',uxFill(t('camPool'),{n:data.filter(n=>n.pool).length}))}else notifyAction(false,'saveFailed',t(status));
 },'primary'));
 foot.append(button(t('cancel'),()=>camDlg.close()));camDlg.className='wide';
 const read=file+' · '+uxFill(t('xlRead'),{n:new Set(parsed.rows.filter(r=>!r.skip).map(r=>r.ip)).size,s:parsed.used})+(parsed.skipped.length?' · '+t('xlSkip')+'：'+parsed.skipped.join('、'):'');
 camDlg.replaceChildren(el('h2',t('xlTitle')),el('p',read),...(p.changed?[]:[el('p',t('xlSame'))]),ckTable(()=>p.rows,view,()=>camImportOpen(file,parsed,view)),foot);camDlg.showModal();
}
// ---- 导出 ----
function camRows(){
 return ckData().map(({ip,srv,chNo,name,camType,camModel,swLoc,pool})=>({ip,srv,chNo,name,camType,camModel,swLoc,pool}));
}
function camExportAsk(view={kind:'all'}){
 if(uxBusy()||window.mbGuard())return;ckReturn=null;camSync();
 const rows=camRows(),sw=rows.filter(r=>!r.swLoc).length,foot=el('footer');
 foot.append(button(t('xlOutAnyway'),async()=>{const d=new Date(),z=x=>String(x).padStart(2,'0'),name='Camera IP addresses in MPP '+z(d.getDate())+'.'+z(d.getMonth()+1)+'.'+d.getFullYear()+'.xlsx';
  try{await HOST.transfer('camera_ips');await downloadFile(camWriteXlsx(rows),name)}catch(e){console.error(e);notifyAction(false,'backupFailed');return}
  camDlg.close();notifyAction(true,'xlOutDone',name)},'primary'),button(t('cancel'),()=>camDlg.close()));camDlg.className='wide';
 camDlg.replaceChildren(el('h2',t('xlOutTitle')),el('p',uxFill(t('xlOutAll'),{n:rows.length,p:rows.filter(r=>r.pool).length})),ckTable(()=>ckData().filter(ckWorst),view,()=>camExportAsk(view)),...(sw?[el('small',uxFill(t('xlSwNote'),{n:sw}))]:[]),foot);camDlg.showModal();
}
function camWriteXlsx(rows){
 const X=s=>String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
 const H='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n',M='http://schemas.openxmlformats.org/spreadsheetml/2006/main',R='http://schemas.openxmlformats.org/officeDocument/2006/relationships',P='http://schemas.openxmlformats.org/package/2006/relationships';
 const heads=['Redni broj','Server','IP adresa kamere','Naziv kamere','Tip kamere','Tip kamere new','Lokacija switch-a'],keys=['chNo','srv','ip','name','camType','camModel','swLoc'],width=[12,16,18.5,62,20,31.5,28];
 const sheets=new Map();for(const r of rows){const k=r.srv||'未归属';(sheets.get(k)||sheets.set(k,[]).get(k)).push(r)}
 const cell=(v,c,i,s)=>v===null||v===''?`<c r="${c}${i}" s="${s}"/>`:typeof v==='number'?`<c r="${c}${i}" s="${s}"><v>${v}</v></c>`:`<c r="${c}${i}" s="${s}" t="inlineStr"><is><t xml:space="preserve">${X(v)}</t></is></c>`;
 const files=[],add=(name,s)=>files.push({name,bytes:new TextEncoder().encode(H+s)});let i=0,types='',list='',rels='';
 for(const [name,rs] of sheets){
  i++;const end=rs.length+1;
  types+=`<Override PartName="/xl/worksheets/sheet${i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/tables/table${i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.table+xml"/>`;
  list+=`<sheet name="${X(name)}" sheetId="${i}" r:id="rId${i}"/>`;rels+=`<Relationship Id="rId${i}" Type="${R}/worksheet" Target="worksheets/sheet${i}.xml"/>`;
  add(`xl/worksheets/sheet${i}.xml`,`<worksheet xmlns="${M}" xmlns:r="${R}"><sheetViews><sheetView workbookViewId="0"${i===1?' tabSelected="1"':''}><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${width.map((w,k)=>`<col min="${k+1}" max="${k+1}" width="${w}" customWidth="1"${k===5?' hidden="1"':''}/>`).join('')}</cols><sheetData><row r="1">${heads.map((h,k)=>cell(h,'ABCDEFG'[k],1,1)).join('')}</row>${rs.map((r,n)=>`<row r="${n+2}">${keys.map((k,c)=>cell(r[k],'ABCDEFG'[c],n+2,0)).join('')}</row>`).join('')}</sheetData><tableParts count="1"><tablePart r:id="rId1"/></tableParts></worksheet>`);
  add(`xl/worksheets/_rels/sheet${i}.xml.rels`,`<Relationships xmlns="${P}"><Relationship Id="rId1" Type="${R}/table" Target="../tables/table${i}.xml"/></Relationships>`);
  add(`xl/tables/table${i}.xml`,`<table xmlns="${M}" id="${i}" name="Table${i}" displayName="Table${i}" ref="A1:G${end}" totalsRowShown="0"><autoFilter ref="A1:G${end}"/><tableColumns count="7">${heads.map((h,k)=>`<tableColumn id="${k+1}" name="${h}"/>`).join('')}</tableColumns><tableStyleInfo name="TableStyleMedium7" showFirstColumn="0" showLastColumn="0" showRowStripes="1" showColumnStripes="0"/></table>`);
 }
 add('xl/workbook.xml',`<workbook xmlns="${M}" xmlns:r="${R}"><sheets>${list}</sheets></workbook>`);
 add('xl/_rels/workbook.xml.rels',`<Relationships xmlns="${P}">${rels}<Relationship Id="rId${i+1}" Type="${R}/styles" Target="styles.xml"/></Relationships>`);
 add('xl/styles.xml',`<styleSheet xmlns="${M}"><fonts count="2"><font><sz val="11"/><name val="Times New Roman"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Times New Roman"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFF79646"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`);
 add('_rels/.rels',`<Relationships xmlns="${P}"><Relationship Id="rId1" Type="${R}/officeDocument" Target="xl/workbook.xml"/></Relationships>`);
 add('[Content_Types].xml',`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${types}</Types>`);
 return new Blob([makeDrawingZip(files)],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'});
}
// 旧副本里已经点过“按表填入”、但图上名称没跟着改的，打开时补上
if(data.some(n=>n.xlName)){save(data.map(n=>n.xlName?camSetName({...n},n.xlName):n),'saved');render()}

// 空白区域：没有设备时，用一个只存区域名的节点（areaSlot）保存；图上画成虚线空框。
Object.assign(copy,{
 "areaAnchorSearch":["关联设备（选填）：搜索编号或名称","Link a device (optional): search code or name","Poveži uređaj (opciono): traži oznaku ili naziv"],
 "areaAnchorLabel":["从哪台设备开始关联？","Start the area from which device?","Od kog uređaja počinje oblast?"],
 "blankPick":["（不关联，先建空白区域）","(none — create a blank area)","(bez uređaja — prazna oblast)"],
 "blankScope":["会先建一个空白区域，之后可以拖设备进去，或在框里新增设备。","Creates a blank area; drag devices in or add new ones later.","Pravi praznu oblast; uređaje dodajte kasnije."],
 "blankHint":["空白区域：把设备拖到这里","Blank area: drag devices here","Prazna oblast: prevucite uređaje ovde"],
 "blankAdd":["＋ 新增设备","＋ Add device","＋ Dodaj uređaj"],
 "blankCreated":["已新建空白区域","Blank area created","Prazna oblast je napravljena"],
 "blankRemove":["删除空白区域“{name}”？里面没有设备。","Delete blank area “{name}”? It has no devices.","Obrisati praznu oblast „{name}“? Nema uređaja."]
});
$('regionSr').closest('label').after($('areaAnchorControls'));
const blankIsEmpty=name=>{const ix=moveIndex(data);return !data.some(n=>!n.areaSlot&&ix.area(n.id)?.area===name)};
function blankNode([area,areaEn,areaSr]){return {id:crypto.randomUUID(),parent:null,areaSlot:true,ip:'',name:area,en:areaEn,area,areaEn,areaSr,areaReview:regionNames.state(),areaPlant:$('regionPlant').value,areaRow:$('regionRow').value}}
// 把没有设备的区域排在图的最下方；返回占用的高度
function blankPlace(layout){
 const W=460,H=170,gap=40,top=-layout.ymin+60,cols=Math.max(1,Math.floor((layout.xmax+gap)/(W+gap)));let i=0;
 for(const n of data){
  if(!n.areaSlot||!n.area||areaBounds.has(n.area))continue;
  const x=(i%cols)*(W+gap),y=top+Math.floor(i/cols)*(H+gap);i++;
  areaBounds.set(n.area,{x,y,r:x+W,b:y+H,en:n.areaEn||n.area,sr:n.areaSr,blank:true});
 }
 return i?60+Math.ceil(i/cols)*(H+gap):0;
}
function blankDraw(shape){
 for(const [name,b] of areaBounds){
  if(!b.blank)continue;
  const w=b.r-b.x,cx=b.x+w/2,font={'font-family':'Segoe UI, Microsoft YaHei, sans-serif'};
  shape('rect',{x:b.x,y:b.y,width:w,height:b.b-b.y,rx:6,fill:'#f3f8f8',stroke:'#0f6b66','stroke-dasharray':'8 6','vector-effect':'non-scaling-stroke','stroke-width':1.3,'data-blank-area':name,'data-area':name,style:'cursor:pointer'});
  shape('text',{x:b.x+14,y:b.y+26,'font-size':15,'font-weight':600,fill:'#1b2430',class:'editable-region-title','data-edit-area':name,...font},areaTitle(name,b.en,b.sr));
  shape('text',{x:cx,y:b.y+78,'font-size':14,'text-anchor':'middle',fill:'#5f6b7a','pointer-events':'none',...font},t('blankHint'));
  shape('rect',{x:cx-75,y:b.y+100,width:150,height:36,rx:7,fill:'#dcefed',stroke:'#0f6b66','vector-effect':'non-scaling-stroke','stroke-width':1,'data-add-area':name,style:'cursor:pointer'});
  shape('text',{x:cx,y:b.y+123,'font-size':14,'font-weight':600,'text-anchor':'middle',fill:'#0b4f4b','data-add-area':name,style:'cursor:pointer',...font},t('blankAdd'));
 }
}
// 在空框里点“＋ 新增设备”：区域已选好，上联默认不连，由用户选择
function addDeviceToArea(name){
 if(projectWriting||photoBusy||window.mbGuard())return;
 showEditor(null,null,true);if(!bundle)return;
 $('parent').value='';$('parent').onchange();
 $('deviceArea').value=name;$('deviceArea').onchange();editorStart=formRevision();
}
if(data.some(n=>n.areaSlot))drawnData=null; // 打开文件时的第一次绘图早于这里，重画一次以显示空框
// 当前选中的区域：点区域名、空框或用区域下拉定位后，右侧面板和“删除”都对准这个区域，不再对着之前选中的设备。
Object.assign(copy,{
 "selArea":["当前选中 · 区域","Selected · area","Izabrana · oblast"],
 "selAreaCount":["里面有 {n} 台设备","{n} device(s) inside","Uređaja: {n}"],
 "selAreaBlank":["空白区域，里面没有设备","Blank area, no devices","Prazna oblast, bez uređaja"],
 "delAreaBtn":["删除区域 {name}","Delete area {name}","Obriši oblast {name}"],
 "delDevBtn":["删除 {name}","Delete {name}","Obriši {name}"],
 "delAreaAsk":["删除区域“{name}”？\n里面的 {n} 台设备和连线都会保留，只去掉这个区域的划分。","Delete area “{name}”?\nIts {n} device(s) and links are kept; only the area grouping is removed.","Obrisati oblast „{name}“?\nUređaji ({n}) i veze ostaju; uklanja se samo oblast."],
 "delDevAsk":["删除设备 {name}？\n下面的 {d} 台设备和 {i} 个 IP 也会一起删除。","Delete device {name}?\n{d} device(s) below it and {i} IPs are deleted too.","Obrisati uređaj {name}?\nBiće obrisano i {d} uređaja ispod i {i} IP adresa."],
 "areaDeleted":["已删除区域","Area deleted","Oblast je obrisana"]
});
let areaSel=null;
const areaDevices=name=>{const ix=moveIndex(data);return data.filter(n=>n.code&&ix.area(n.id)?.area===name).length};
function selectArea(name){
 if(window.mbPreviewing||!data.some(n=>n.area===name))return;
 areaSel=name;selected=null;multi.clear();mbChanged=new Set();render();
}
function removeArea(name){
 if(projectWriting||photoBusy||window.mbGuard())return;
 const count=areaDevices(name),display=parentAreaTitle(name);
 if(!window.confirm(uxFill(t(count?'delAreaAsk':'blankRemove'),{name:display,n:count}))){notifyAction(null,'cancelled');return}
 const next=data.filter(n=>!(n.areaSlot&&n.area===name)).map(n=>{if(n.area!==name)return n;const {area,areaEn,areaSr,areaReview,areaPlant,areaRow,...rest}=n;return rest});
 if(!save(next,'areaRemoved')){notifyAction(false,'delFail',t(status));return}
 areaSel=null;render();applyView(world);notifyAction(true,'areaDeleted',display);
}
const areaJumpPrev=$('areaJump').onchange;
$('areaJump').onchange=()=>{const v=$('areaJump').value,picking=moveSession?.picking;areaJumpPrev();if(v&&v!==NEW_AREA&&!picking&&areaBounds.has(v)){selectArea(v);$('areaJump').value=v}};
pnlDel.onclick=()=>{if(areaSel)removeArea(areaSel);else $('remove').onclick()};
const areaPanelPrev=window.renderPanel;
window.renderPanel=(n,detail,map,groups)=>{
 if(areaSel&&(n||multi.size||!data.some(x=>x.area===areaSel)))areaSel=null;
 areaPanelPrev(n,detail,map,groups);
 if(!areaSel){if(multi.size)pnlDel.disabled=true;else if(n)pnlDel.textContent=isTitle(n)?t('titleDelAll'):uxFill(t('delDevBtn'),{name:n.code||n.ip||label(n)});return}
 const name=areaSel,count=areaDevices(name),wrap=el('div');wrap.className='pnl';
 const title=el('div',parentAreaTitle(name));title.className='pnl-title';
 const acts=el('div');acts.className='ux-row';
 acts.append(pnlBtn('pnlAreaEdit',()=>openRegionFromMap(name)),pnlBtn('blankAdd',()=>addDeviceToArea(name)));
 wrap.append(el('small',t('selArea')),title,el('p',count?uxFill(t('selAreaCount'),{n:count}):t('selAreaBlank')),acts);
 detail.replaceChildren(wrap);
 pnlDel.disabled=projectWriting||photoBusy;pnlDel.textContent=uxFill(t('delAreaBtn'),{name:parentAreaTitle(name)});
};

// ===== 图固定、右侧单独滚动；定位后图和详情同时可见（副本 17 试用，可整步去掉） =====
const viewNav=document.querySelector('main>nav'),viewLayout=document.querySelector('.layout');let viewLast=null;
// 右侧高度 = 从它当前的位置到屏幕底部
function viewSize(){
 const top=viewNav.offsetHeight+8,at=Math.max(top,viewLayout.getBoundingClientRect().top);
 document.documentElement.style.setProperty('--view-top',top+'px');aside.style.setProperty('--view-h',Math.max(260,innerHeight-at-10)+'px');
}
addEventListener('scroll',viewSize,{passive:true});addEventListener('resize',viewSize);new ResizeObserver(viewSize).observe(viewNav);viewSize();
const viewWide=()=>matchMedia('(min-width:821px)').matches;
// 右侧滚到选中的 IP
function viewRow(){
 if(!viewWide())return;const bar=pnlBar.offsetHeight+6,row=document.querySelector('#detail :is(.pnl-row,.pnl-grp).on')||document.querySelector('#detail .cam-box');
 aside.scrollTop=row?Math.max(0,aside.scrollTop+row.getBoundingClientRect().top-aside.getBoundingClientRect().top-bar):0;
}
// 图和右侧都放进屏幕，不用再上下找
window.viewFocus=()=>{
 if(!viewWide()){document.querySelector('#detail .cam-box')?.scrollIntoView({block:'nearest'});return}
 scrollTo(0,Math.max(0,scrollY+viewLayout.getBoundingClientRect().top-viewNav.offsetHeight-8));viewSize();viewRow();
};
const viewPanelPrev=window.renderPanel;
window.renderPanel=(n,detail,map,groups)=>{
 const own=aside.contains(document.activeElement),keep=aside.scrollTop;viewPanelPrev(n,detail,map,groups);
 if(selected!==viewLast&&!own)viewRow();else aside.scrollTop=keep;viewLast=selected;
};
pnlAdd.addEventListener('click',()=>{aside.scrollTop=0});
// 图上给选中的 IP 加底色，比只变文字颜色更容易看到
const viewPaintPrev=window.multiPaint;
window.multiPaint=()=>{
 viewPaintPrev?.();svg.querySelectorAll('.view-hit').forEach(e=>e.remove());
 const n=selected&&indexes().map.get(selected);if(!n?.ip)return;
 const texts=[...svg.querySelectorAll('text.selected-shape')].filter(e=>e.getAttribute('data-id')===selected);if(!texts.length)return;
 const b=texts.map(e=>e.getBBox()),x=Math.min(...b.map(v=>v.x))-5,y=Math.min(...b.map(v=>v.y))-3,r=document.createElementNS('http://www.w3.org/2000/svg','rect');
 for(const [k,v] of Object.entries({class:'view-hit',x,y,width:Math.max(...b.map(v=>v.x+v.width))-x+5,height:Math.max(...b.map(v=>v.y+v.height))-y+3,rx:4,'vector-effect':'non-scaling-stroke'}))r.setAttribute(k,v);
 texts[0].before(r);
};

// 右侧面板平时收起，选中设备、IP 或区域时滑出；点空白处、“关闭”或 Esc 收回（用户 2026-12-24）
const drawerPrev=window.renderPanel;let drawerTimer=0;
window.renderPanel=(n,detail,map,groups)=>{
 const old=[...detail.childNodes];drawerPrev(n,detail,map,groups);
 const open=!!(n||multi.size||areaSel);clearTimeout(drawerTimer);
 document.body.classList.toggle('panel-open',open);aside.setAttribute('aria-hidden',String(!open));$('drawingFocus').disabled=!boundsByNode.has(selected);
 if(!open){detail.replaceChildren(...old);drawerTimer=setTimeout(()=>detail.replaceChildren(),250)} // 内容等滑出去再清掉
};
window.closePanel=()=>{
 if(!document.body.classList.contains('panel-open')||window.mbGuard())return;
 selected=areaSel=null;multi.clear();mbChanged=new Set();mbSel={area:undefined,up:undefined};$('areaJump').value='';render();
};
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!e.defaultPrevented&&!window.mbPreviewing&&!moveSession?.picking&&!document.querySelector('dialog[open]')&&!e.target.closest('input,select,textarea'))closePanel();
});

// 只能看的人：输入框锁住，修改按钮由 app.css 隐藏
const hostPanelPrev=window.renderPanel;
window.renderPanel=(n,detail,map,groups)=>{hostPanelPrev(n,detail,map,groups);if(!HOST.canEdit)for(const i of aside.querySelectorAll('input,select,textarea'))i.disabled=true};
window.uxReady=true;
render();
HOST.app={validate,nodes:()=>data,dirty:projectDirty,flush:sendToServer,exportData,setLang(i){if(window.mbPreviewing)mbCancel();lang=i;render()}};

