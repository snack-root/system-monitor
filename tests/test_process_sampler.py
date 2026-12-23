from queue import Queue
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import psutil

from app.process_sampler import ProcessSampler, sample_processes


class ProcessSamplerTests(unittest.TestCase):
    def test_sample_retains_process_metrics(self):
        proc = Mock()
        proc.info = dict(pid=42, name="demo", username="PC\\user", status="running",
                         num_threads=3, memory_info=SimpleNamespace(rss=2048),
                         memory_percent=1.234, create_time=100)
        proc.cpu_percent.return_value = 14
        with patch("app.process_sampler.psutil.process_iter", return_value=[proc]):
            rows = sample_processes(2)
        self.assertEqual(rows, [dict(pid=42, name="demo", user="user", status="running",
                                     threads=3, cpu=7, mem=1.23, rss=2048, started=100)])

    def test_disappearing_process_is_skipped(self):
        proc = Mock()
        proc.info = dict(pid=42, name="demo", username="user", status="running", num_threads=1)
        proc.cpu_percent.side_effect = psutil.NoSuchProcess(42)
        with patch("app.process_sampler.psutil.process_iter", return_value=[proc]):
            self.assertEqual(sample_processes(2), [])

    def test_poll_returns_latest_without_blocking(self):
        sampler = ProcessSampler(2)
        sampler.output = Queue()
        sampler.output.put([{"pid": 1}])
        sampler.output.put([{"pid": 2}])
        self.assertEqual(sampler.poll(), [{"pid": 2}])
        self.assertIsNone(sampler.poll())

    def test_stop_cleans_up_owned_worker(self):
        context = Mock()
        process = context.Process.return_value
        process.is_alive.side_effect = [True, False]
        sampler = ProcessSampler(2)
        with patch("app.process_sampler.multiprocessing.get_context", return_value=context):
            sampler.start()
            sampler.start()
        process.start.assert_called_once()
        sampler.stop()
        context.Event.return_value.set.assert_called_once()
        process.terminate.assert_called_once()
        process.close.assert_called_once()
        context.Queue.return_value.close.assert_called_once()
        self.assertIsNone(sampler.process)
        sampler.stop()


if __name__ == "__main__":
    unittest.main()
