#pragma once
#include <condition_variable>
#include <mutex>
#include <pthread.h>

namespace harbour {
// One producer (the command processor), one sleeping helper, one retired pool.
// Only the producer calls Start, Complete and Drain. No queue or device idle wait.
class PoolReset {
 public:
  ~PoolReset() {
    if (!started_) return;
    Drain();
    {
      std::lock_guard<std::mutex> guard(lock_);
      stopping_ = true;
    }
    wake_.notify_one();
    pthread_join(worker_, nullptr);
  }

  void Start(PFN_vkResetCommandPool reset, VkDevice device, VkCommandPool pool) {
    if (failed_ || pending_) return;
    if (!started_) {
      if (pthread_create(&worker_, nullptr, Run, this)) {
        failed_ = true;
        return;
      }
      started_ = true;
    }
    {
      std::lock_guard<std::mutex> guard(lock_);
      reset_ = reset;
      device_ = device;
      pool_ = pool;
      busy_ = pending_ = true;
    }
    wake_.notify_one();
  }

  VkResult Complete(PFN_vkResetCommandPool reset, VkDevice device, VkCommandPool pool) {
    if (pending_) {
      Drain();
      if (result_ != VK_SUCCESS || (device == device_ && pool == pool_)) return result_;
    }
    return reset(device, pool, 0);
  }

  void Drain() {
    if (!pending_) return;
    std::unique_lock<std::mutex> guard(lock_);
    done_.wait(guard, [this] { return !busy_; });
    pending_ = false;
  }

 private:
  static void* Run(void* context) {
    auto& self = *static_cast<PoolReset*>(context);
    std::unique_lock<std::mutex> guard(self.lock_);
    for (;;) {
      self.wake_.wait(guard, [&] { return self.stopping_ || self.busy_; });
      if (self.stopping_) return nullptr;
      guard.unlock();
      self.result_ = self.reset_(self.device_, self.pool_, 0);
      guard.lock();
      self.busy_ = false;
      self.done_.notify_one();
    }
  }

  std::mutex lock_;
  std::condition_variable wake_, done_;
  pthread_t worker_{};
  bool started_ = false, failed_ = false, pending_ = false, stopping_ = false, busy_ = false;
  PFN_vkResetCommandPool reset_{};
  VkDevice device_{};
  VkCommandPool pool_{};
  VkResult result_{};
};
}  // namespace harbour
