/* Ticket images are rendered server-side; this only builds descriptive alt text. */
(function (global) {
  'use strict';

  function alt(b) {
    var time = function (v) {
      var d = global.QSUI.parseDate(v);
      if (!d) return '—';
      var hour = d.getHours() % 12 || 12;
      return String(hour).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0') +
        (d.getHours() < 12 ? ' AM' : ' PM');
    };
    var amount = Number(b.estimated_amount || 0).toLocaleString('en-IN', {
      minimumFractionDigits: 2, maximumFractionDigits: 2
    });
    return 'QSPARK parking ticket. Reference ' + (b.booking_reference || 'unknown') +
      '. Status ' + (b.booking_status || 'unknown') +
      '. Slot ' + (b.slot_number || 'unknown') + ', floor ' + (b.floor_code || 'unknown') +
      '. Vehicle ' + (b.vehicle_number || 'unknown') + ', ' + (b.vehicle_type || 'unknown') +
      '. Entry ' + time(b.booked_from) + ', exit ' + time(b.booked_until) +
      '. Amount ₹ ' + amount + '. Valid on booking date.';
  }

  global.QSTicket = { alt: alt };
})(window);
