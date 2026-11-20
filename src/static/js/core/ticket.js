/* QSPARK parking ticket renderer + PNG download.
   Mirrors the .ticket styles in app.css — update both if the card changes. */
(function (global) {
  'use strict';

  var U = global.QSUI;
  var LOGO = '/static/images/logo-light.webp';

  var STATUSES = {
    CONFIRMED: { label: 'Active', icon: 'check_circle', tone: '' },
    COMPLETED: { label: 'Completed', icon: 'check_circle', tone: 'is-blue' },
    HELD: { label: 'Held', icon: 'schedule', tone: 'is-amber' },
    CANCELLED: { label: 'Cancelled', icon: 'cancel', tone: 'is-slate' },
    EXPIRED: { label: 'Expired', icon: 'event_busy', tone: 'is-slate' }
  };

  function pad(n) { return String(n).padStart(2, '0'); }
  function clock(value) {
    var d = U.parseDate(value);
    return d ? pad(d.getHours()) + ':' + pad(d.getMinutes()) : '—';
  }
  function clock12(value) {
    var d = U.parseDate(value);
    if (!d) return '—';
    var h = d.getHours(), ap = h >= 12 ? 'PM' : 'AM';
    return ((h % 12) || 12) + ':' + pad(d.getMinutes()) + ' ' + ap;
  }
  function day(value) {
    var d = U.parseDate(value);
    return d ? d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '—';
  }
  function amount(value) {
    return '₹ ' + Number(value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function floor(b) { return b.floor_code || String(b.slot_number || '').split('-')[0] || '—'; }
  function status(b) { return STATUSES[b.booking_status] || { label: b.booking_status || '—', icon: 'info', tone: 'is-slate' }; }

  function cell(label, value) {
    return '<div><div class="ticket-label">' + label + '</div><div class="ticket-value">' + U.esc(value) + '</div></div>';
  }
  function row(a, b) { return '<div class="ticket-row">' + a + b + '</div>'; }

  function qrPanel(qr, ref) {
    if (qr) {
      var src = 'data:image/png;base64,' + qr;
      return '<div class="ticket-qr"><img alt="QR code for ' + U.esc(ref) + '" role="button" tabindex="0" title="Tap to enlarge" src="' + src + '" data-qr-enlarge="' + U.esc(ref) + '" data-qr-src="' + src + '"></div>' +
        '<span class="ticket-scan">Tap to enlarge · Scan at gate</span>';
    }
    return '<div class="ticket-qr ticket-qr-empty"><span class="material-symbols-outlined" aria-hidden="true">qr_code_2</span></div>' +
      '<span class="ticket-scan">QR not available</span>';
  }

  function html(b, qr) {
    var s = status(b);
    var until = b.booking_status === 'CONFIRMED'
      ? '<div class="ticket-valid">Valid until ' + U.esc(clock12(b.booked_until)) + '</div>' : '';
    var statusCell = '<div><div class="ticket-label">Status</div>' +
      '<div class="ticket-status ' + s.tone + '"><span class="material-symbols-outlined" aria-hidden="true">' + s.icon + '</span> ' + U.esc(s.label) + '</div>' + until + '</div>';
    return '<div class="ticket">' +
      '<div class="ticket-left">' +
        '<div class="ticket-brand"><img src="' + LOGO + '" alt="QSPARK"><span>Parking Ticket</span></div>' +
        row(cell('Slot', b.slot_number), cell('Floor', floor(b))) +
        row(cell('Vehicle', b.vehicle_number), cell('Type', b.vehicle_type)) +
        row(cell('Date', day(b.booked_from)), cell('Booked slot', clock(b.booked_from) + ' – ' + clock(b.booked_until))) +
        row(cell('Amount', amount(b.estimated_amount)), statusCell) +
        '<div class="ticket-ref">Ref: ' + U.esc(b.booking_reference) +
          ' <button type="button" class="ticket-copy" data-copy-ref="' + U.esc(b.booking_reference) + '" aria-label="Copy booking reference" title="Copy reference"><span class="material-symbols-outlined" aria-hidden="true">content_copy</span></button>' +
          ' · Valid on booking date</div>' +
      '</div>' +
      '<div class="ticket-right">' + qrPanel(qr, b.booking_reference) + '</div>' +
    '</div>';
  }

  function load(src) {
    return new Promise(function (resolve) {
      if (!src) { resolve(null); return; }
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { resolve(null); };
      img.src = src;
    });
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function canvas(b, logo, qrImg) {
    var W = 900, H = 460;
    var el = document.createElement('canvas');
    el.width = W * 2;
    el.height = H * 2;
    var ctx = el.getContext('2d');
    ctx.scale(2, 2);

    ctx.fillStyle = '#ffffff';
    roundRect(ctx, 0, 0, W, H, 20);
    ctx.fill();
    ctx.strokeStyle = '#e2e8f0';
    ctx.lineWidth = 1;
    ctx.stroke();

    ctx.save();
    ctx.setLineDash([6, 6]);
    ctx.strokeStyle = '#cbd5e1';
    ctx.beginPath();
    ctx.moveTo(560, 20);
    ctx.lineTo(560, H - 20);
    ctx.stroke();
    ctx.restore();

    if (logo) ctx.drawImage(logo, 32, 26, 76, 20);
    ctx.fillStyle = '#64748b';
    ctx.font = '700 11px sans-serif';
    ctx.fillText('PARKING TICKET', 116, 41);

    var rows = [
      [['Slot', String(b.slot_number || '—')], ['Floor', floor(b)]],
      [['Vehicle', String(b.vehicle_number || '—')], ['Type', String(b.vehicle_type || '—')]],
      [['Date', day(b.booked_from)], ['Booked slot', clock(b.booked_from) + ' – ' + clock(b.booked_until)]],
      [['Amount', amount(b.estimated_amount)], null]
    ];
    var y = 96;
    rows.forEach(function (pair) {
      pair.forEach(function (item, i) {
        if (!item) return;
        var x = 32 + i * 248;
        ctx.fillStyle = '#64748b';
        ctx.font = '600 10px sans-serif';
        ctx.fillText(item[0].toUpperCase(), x, y);
        ctx.fillStyle = '#0f172a';
        ctx.font = '700 16px sans-serif';
        ctx.fillText(item[1], x, y + 22);
      });
      y += 64;
    });

    var s = status(b);
    var toneBg = s.tone === 'is-amber' ? '#fef3c7' : s.tone === 'is-slate' ? '#f1f5f9' : '#ecfdf5';
    var toneFg = s.tone === 'is-amber' ? '#92400e' : s.tone === 'is-slate' ? '#475569' : '#047857';
    ctx.fillStyle = '#64748b';
    ctx.font = '600 10px sans-serif';
    ctx.fillText('STATUS', 280, y);
    ctx.font = '700 12px sans-serif';
    var pillWidth = ctx.measureText(s.label).width + 36;
    ctx.fillStyle = toneBg;
    roundRect(ctx, 280, y + 8, pillWidth, 24, 12);
    ctx.fill();
    ctx.strokeStyle = toneFg;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(289, y + 20);
    ctx.lineTo(293, y + 24);
    ctx.lineTo(300, y + 16);
    ctx.stroke();
    ctx.fillStyle = toneFg;
    ctx.fillText(s.label, 307, y + 24);
    if (b.booking_status === 'CONFIRMED') {
      ctx.fillStyle = '#64748b';
      ctx.font = '10px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('Valid until ' + clock12(b.booked_until), 280, y + 46);
      ctx.textAlign = 'left';
    }

    ctx.fillStyle = '#64748b';
    ctx.font = '11px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('Ref: ' + b.booking_reference + ' · Valid on booking date', 280, 414);

    ctx.fillStyle = '#ffffff';
    roundRect(ctx, 650, 90, 160, 160, 8);
    ctx.fill();
    ctx.strokeStyle = '#e2e8f0';
    ctx.lineWidth = 1;
    ctx.stroke();
    if (qrImg) {
      ctx.drawImage(qrImg, 656, 96, 148, 148);
    } else {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '11px sans-serif';
      ctx.fillText('QR not available', 730, 175);
    }
    ctx.fillStyle = '#64748b';
    ctx.font = '700 10px sans-serif';
    ctx.fillText(qrImg ? 'TAP TO ENLARGE · SCAN AT GATE' : 'QR NOT AVAILABLE', 730, 270);
    ctx.textAlign = 'left';

    ctx.save();
    ctx.globalCompositeOperation = 'destination-out';
    ctx.beginPath(); ctx.arc(560, 0, 11, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(560, H, 11, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
    return el;
  }

  async function download(b, qr) {
    var imgs = await Promise.all([load(LOGO), load(qr ? 'data:image/png;base64,' + qr : null)]);
    var el = canvas(b, imgs[0], imgs[1]);
    var name = b.booking_reference + '.png';
    if (el.toBlob) {
      el.toBlob(function (blob) {
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = name;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
      }, 'image/png');
    } else {
      var a = document.createElement('a');
      a.href = el.toDataURL('image/png');
      a.download = name;
      a.click();
    }
  }

  function enlargeQr(img) {
    var d = document.getElementById('qrFullscreen');
    if (!d) {
      d = document.createElement('dialog');
      d.id = 'qrFullscreen';
      d.className = 'qr-fullscreen';
      d.innerHTML = '<button type="button" class="qr-full-close" aria-label="Close">&times;</button>' +
        '<img alt="Enlarged QR code"><p class="qr-full-ref"></p>';
      document.body.appendChild(d);
      d.querySelector('.qr-full-close').addEventListener('click', function () { d.close(); });
      d.addEventListener('click', function (e) { if (e.target === d) d.close(); });
    }
    d.querySelector('img').src = img.getAttribute('data-qr-src');
    d.querySelector('.qr-full-ref').textContent = img.getAttribute('data-qr-enlarge');
    d.showModal();
  }

  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    var img = t.closest('[data-qr-enlarge]');
    if (img) { enlargeQr(img); return; }
    var btn = t.closest('[data-copy-ref]');
    if (btn && navigator.clipboard) {
      navigator.clipboard.writeText(btn.getAttribute('data-copy-ref')).then(function () {
        if (global.QSUI) global.QSUI.toast('Reference copied.', 'success');
      }).catch(function () {});
    }
  });
  document.addEventListener('keydown', function (e) {
    if ((e.key === 'Enter' || e.key === ' ') && e.target && e.target.hasAttribute && e.target.hasAttribute('data-qr-enlarge')) {
      e.preventDefault();
      enlargeQr(e.target);
    }
  });

  global.QSTicket = { html: html, download: download, clock: clock, amount: amount };
})(window);
