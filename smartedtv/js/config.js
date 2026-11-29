window.SMARTEDTV_CONFIG = {
  appName: "SMARTEDTV",
  checkoutUrl: "https://pay.cakto.com.br/nkvbegd_1323120",
  apkShareUrl: "https://www.dropbox.com/scl/fi/ixfw289m0sibcyfyrxf9g/SMARTEDTV.apk?rlkey=z59708sngkysw0c1ntmmur6lv&st=okcfec6i&dl=0",
  apkDownloadUrl: "https://www.dropbox.com/scl/fi/ixfw289m0sibcyfyrxf9g/SMARTEDTV.apk?rlkey=z59708sngkysw0c1ntmmur6lv&st=okcfec6i&dl=1",
  plans: [
    { id: "10min", label: "10 min" },
    { id: "1month", label: "1 mês" }
  ],
  defaultPlan: "10min",

  // ===== VAST ClickAdilla - ATIVO (TV + Mobile) =====
  // AD Code ID: #474056
  // AD Code name: SMARTED
  // Spot ID: 1508180
  vastTagUrl: "https://vast.yomeno.xyz/vast?spot_id=1508180",
  adTimeoutMs: 10000,
  vastAdCodeId: "474056",
  vastAdCodeName: "SMARTED",

  // ===== AdMob - DESATIVADO para teste do VAST =====
  admob: {
    enabled: false
  }
};
