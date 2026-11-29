/* Runtime diagnostic only. No APK modification. Hook installation itself may
 * load classes; events demonstrate execution, not that initialization worked.
 * Java.perform can miss startup activity before classloader availability. */
'use strict';
Java.perform(function () {
  const targets = {
    'com.google.android.gms.ads.MobileAdsInitProvider': ['$init', 'attachInfo', 'onCreate'],
    'com.google.android.gms.ads.internal.client.zzek': ['$init', 'attachInfo', 'onCreate'],
    'com.google.android.gms.internal.ads.zzbqx': ['zzb'],
    'com.google.android.gms.ads.MobileAds': ['initialize', 'setRequestConfiguration'],
    'com.google.android.gms.ads.AdService': ['$init', 'onHandleIntent'],
    'com.google.android.gms.ads.AdActivity': ['$init', 'onCreate', 'onResume'],
    'com.google.android.gms.ads.appopen.AppOpenAd': ['load', 'show'],
    'com.google.android.gms.ads.interstitial.InterstitialAd': ['load', 'show'],
    'smartedtv.full.SmartAds': ['init', 'adsPermitidos'],
    'smartedtv.full.AdTela': ['onCreate', 'carregar'],
    'smartedtv.full.AtualizaActivity': ['onCreate'],
    'smartedtv.full.AppOpenActivity': ['carregar'],
    'smartedtv.full.PreRollActivity': ['carregar'],
    'smartedtv.full.AppOpenActivity$1': ['onAdLoaded'],
    'smartedtv.full.PreRollActivity$1': ['onAdLoaded']
  };
  Object.keys(targets).forEach(function (name) {
    try {
      const cls = Java.use(name);
      targets[name].forEach(function (method) {
        try {
          if (!cls[method]) { send({event: 'method_unavailable', method: name + '.' + method}); return; }
          const overloads = cls[method].overloads;
          overloads.forEach(function (original) {
            original.implementation = function () {
              send({event: 'hit', method: name + '.' + method});
              return original.apply(this, arguments);
            };
          });
          send({event: 'hooked', method: name + '.' + method, overloads: overloads.length});
        } catch (e) { send({event: 'hook_error', method: name + '.' + method, error: e.name || 'error'}); }
      });
    } catch (e) { send({event: 'class_unavailable', method: name, error: e.name || 'error'}); }
  });
  send({event: 'hooks_ready'});
});
