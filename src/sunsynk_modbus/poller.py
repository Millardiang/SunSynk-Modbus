"""Polling loop: read the inverter, track health, feed the outputs."""
import logging
import threading
import time

from .outputs import Status, source_label

log = logging.getLogger(__name__)


class Poller:
    def __init__(self, inverter, outputs, poll_interval=10, stale_after=60):
        self.inverter = inverter
        self.outputs = list(outputs)
        self.poll_interval = float(poll_interval)
        self.stale_after = float(stale_after)
        self.latest = {}
        self.last_good = 0.0
        self.serial = None
        self.reads_total = 0
        self.reads_ok = 0
        self.failures = 0
        self._last_connected = None
        self._stop = threading.Event()

    def is_connected(self, now=None):
        return bool(self.last_good) and ((now or time.time()) - self.last_good) <= self.stale_after

    def status(self):
        return Status(dict(self.latest), self.is_connected(), self.last_good, self.serial,
                      self.reads_total, self.reads_ok,
                      source_label(self.inverter.port, self.inverter.modbus_id))

    def poll_once(self):
        self.reads_total += 1
        try:
            if self.serial is None:
                self.serial = self.inverter.read_serial_number()
                log.info("inverter serial %s on %s id %d",
                         self.serial, self.inverter.port, self.inverter.modbus_id)
            self.latest = self.inverter.read()
            self.last_good = time.time()
            self.reads_ok += 1
            if self.failures:
                log.info("inverter reads recovered after %d failures", self.failures)
            self.failures = 0
        except Exception as e:
            self.failures += 1
            if self.failures <= 3 or self.failures % 30 == 0:
                log.warning("inverter read failed (%d in a row): %s", self.failures, e)
            if self.failures >= 3:
                self.inverter.close()  # fresh serial connection next time

        connected = self.is_connected()
        if connected != self._last_connected:
            log.info("inverter data %s", "online" if connected else "STALE/offline")
            self._last_connected = connected

        st = self.status()
        for out in self.outputs:
            try:
                out.publish(st)
            except Exception as e:
                log.error("%s output failed: %s", out.name, e)
        return st

    def run(self):
        """Poll until stop() is called."""
        for out in self.outputs:
            out.start()
        log.info("polling %s every %ss -> %s", self.inverter.port, self.poll_interval,
                 ", ".join(o.name for o in self.outputs) or "no outputs")
        try:
            while not self._stop.is_set():
                started = time.time()
                self.poll_once()
                self._stop.wait(max(0.0, self.poll_interval - (time.time() - started)))
        finally:
            st = self.status()
            for out in self.outputs:
                try:
                    out.stop(st)
                except Exception as e:
                    log.error("%s output stop failed: %s", out.name, e)
            self.inverter.close()
            log.info("stopped")

    def stop(self):
        self._stop.set()
