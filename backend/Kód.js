// NASTAVENÍ: Zde vložte ID složky z Google Drive
const FOLDER_ID = "10ylnaEPV7P04sxLUH7geGx4peZWsqm4n"; 

function doPost(e) {
  try {
    const rawData = JSON.parse(e.postData.contents);
    const timeZone = Session.getScriptTimeZone();

    // 1. RAW DATA (Beze změny)
    if (rawData.rawCsv && typeof rawData.rawCsv === 'string' && rawData.rawCsv.length > 0) {
       const dateStr = Utilities.formatDate(new Date(), timeZone, "yyyy-MM-dd");
       const hourStr = Utilities.formatDate(new Date(), timeZone, "HH");
       saveToDrive(`Lod_Log_${dateStr}_H${hourStr}.csv`, rawData.rawCsv);
    }

    // 2. MAX DATA (Upravená struktura)
    if (rawData.maxCsv && typeof rawData.maxCsv === 'string' && rawData.maxCsv.length > 0) {
       const name = rawData.maxFilename || "Lod_Log_Max_Unknown.csv";
       saveToDrive(name, rawData.maxCsv);
    }
    
    return ContentService.createTextOutput("OK");
  } catch (error) {
    return ContentService.createTextOutput("Error");
  }
}

function saveToDrive(fileName, content) {
  // Vrátný (kontrola prázdných dat)
  if (content === undefined || content === null || content === "undefined" || content.trim() === "") {
    return; 
  }

  const folder = DriveApp.getFolderById(FOLDER_ID);
  const files = folder.getFilesByName(fileName);
  
  if (files.hasNext()) {
    // PŘIPOJENÍ K EXISTUJÍCÍMU SOUBORU
    let file = files.next();
    let current = file.getBlob().getDataAsString();
    if (current.length > 0 && current.slice(-1) !== "\n") current += "\n";
    file.setContent(current + content);
  } else {
    // VYTVOŘENÍ NOVÉHO SOUBORU (ZDE JE ZMĚNA HLAVIČKY)
    let header = "";
    
    if (fileName.indexOf("Lod_Log_Max") > -1) {
      // Nová hlavička pro Maxima: Čas, Max G, Min/Max Beta, Min/Max Gamma
      header = "Cas_ms;Max_TotalG;Min_Beta;Max_Beta;Min_Gamma;Max_Gamma\n";
    } else {
      // Klasická hlavička pro Raw data
      header = "Cas_ms;AccX;AccY;AccZ;TotalG;Beta;Gamma\n";
    }
    
    folder.createFile(fileName, header + content, MimeType.CSV);
  }
}

function doGet(e) {
  return ContentService.createTextOutput("Backend v3.7 (Min/Max Columns)");
}

function checkHealth() {
  const folder = DriveApp.getFolderById(FOLDER_ID);
  const files = folder.getFiles();
  
  let newestTime = 0;
  
  // Najdi nejnovější soubor
  while (files.hasNext()) {
    let f = files.next();
    if (f.getName().indexOf("Lod_Log") > -1) {
      let t = f.getLastUpdated().getTime();
      if (t > newestTime) newestTime = t;
    }
  }
  
  const now = new Date().getTime();
  const diffMinutes = (now - newestTime) / 60000;
  
  // Pokud je ticho déle než 15 minut, pošli email
  if (diffMinutes > 15) {
    // Abychom neposílali email každých 15 minut celou noc, zkontrolujeme, 
    // jestli už jsme ho neposlali. Použijeme PropertiesService.
    const props = PropertiesService.getScriptProperties();
    const alertSent = props.getProperty("ALERT_SENT");
    
    if (alertSent !== "true") {
      MailApp.sendEmail({
        to: Session.getActiveUser().getEmail(), // Pošle to na váš Gmail
        subject: "⚠️ ALARM: Lodní Logger přestal zapisovat!",
        htmlBody: `<h1>Pozor!</h1><p>Už je to <b>${Math.floor(diffMinutes)} minut</b> od posledního záznamu.</p><p>Zkontrolujte telefon/baterii.</p>`
      });
      
      // Poznačíme si, že email odešel
      props.setProperty("ALERT_SENT", "true");
    }
  } else {
    // Pokud systém běží, resetujeme příznak, aby příští výpadek mohl znovu poslat email
    PropertiesService.getScriptProperties().setProperty("ALERT_SENT", "false");
  }
}