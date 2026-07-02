/**
 * 添加记录页
 * 功能：选择照片（最多9张）、编辑留言、保存到本地持久化存储
 * 照片通过 FileSystemManager 存入本地文件系统，重启后不会丢失
 */

Page({

  data: {
    photos: [],             // [{path: '本地路径'}]
    maxPhotos: 9,
    content: '',
    contentLength: 0,
    maxContentLength: 500,
    isSubmitting: false,
    selectedDate: '',       // "YYYY-MM-DD"
    selectedTime: '',       // "HH:mm"
    displayDate: '',        // 格式化后的显示文本
  },

  onLoad: function () {
    // 默认选中当前日期和时间
    var now = new Date();
    var year = now.getFullYear();
    var month = pad(now.getMonth() + 1);
    var day = pad(now.getDate());
    var hour = pad(now.getHours());
    var minute = pad(now.getMinutes());
    var dateStr = year + '-' + month + '-' + day;
    var timeStr = hour + ':' + minute;
    this.setData({
      selectedDate: dateStr,
      selectedTime: timeStr,
      displayDate: year + '年' + month + '月' + day + '日 ' + hour + ':' + minute,
    });
    this.updateContentLength();
  },

  onDateChange: function (e) {
    var dateStr = e.detail.value;
    this.setData({ selectedDate: dateStr });
    this.updateDisplayDate(dateStr, this.data.selectedTime);
  },

  onTimeChange: function (e) {
    var timeStr = e.detail.value;
    this.setData({ selectedTime: timeStr });
    this.updateDisplayDate(this.data.selectedDate, timeStr);
  },

  updateDisplayDate: function (dateStr, timeStr) {
    var parts = dateStr.split('-');
    var timeParts = timeStr.split(':');
    if (parts.length === 3 && timeParts.length === 2) {
      this.setData({
        displayDate: parts[0] + '年' + parseInt(parts[1]) + '月' + parseInt(parts[2]) + '日 ' + timeParts[0] + ':' + timeParts[1],
      });
    }
  },

  getSelectedTimestamp: function () {
    var dateStr = this.data.selectedDate;
    var timeStr = this.data.selectedTime;
    if (!dateStr || !timeStr) return Date.now();
    // 用 "YYYY-MM-DDTHH:mm" 格式解析为本地时间戳
    var dt = dateStr + 'T' + timeStr + ':00';
    return new Date(dt).getTime();
  },

  /**
   * 选择照片
   */
  choosePhotos: function () {
    var that = this;
    var remaining = this.data.maxPhotos - this.data.photos.length;

    if (remaining <= 0) {
      wx.showToast({ title: '最多上传' + this.data.maxPhotos + '张照片', icon: 'none' });
      return;
    }

    wx.chooseImage({
      count: remaining,
      sizeType: ['compressed'],
      sourceType: ['album', 'camera'],
      success: function (res) {
        console.log('[选图] 选了 ' + res.tempFiles.length + ' 张');
        var newPhotos = res.tempFiles.map(function (file) {
          return { path: file.path };
        });
        that.setData({
          photos: that.data.photos.concat(newPhotos),
        });
      },
      fail: function (err) {
        console.error('[选图] 失败:', err);
      }
    });
  },

  /**
   * 预览照片
   */
  previewPhoto: function (e) {
    var index = e.currentTarget.dataset.index;
    var urls = this.data.photos.map(function (p) { return p.path; });
    wx.previewImage({ current: urls[index], urls: urls });
  },

  /**
   * 删除已选照片
   */
  removePhoto: function (e) {
    var index = e.currentTarget.dataset.index;
    var photos = this.data.photos;
    // 如果已持久化，删除本地文件
    if (photos[index].saved) {
      try {
        wx.getFileSystemManager().unlinkSync(photos[index].path);
      } catch (e) { /* 文件可能已删除，忽略 */ }
    }
    photos.splice(index, 1);
    this.setData({ photos: photos });
  },

  /**
   * 留言输入
   */
  onContentInput: function (e) {
    var value = e.detail.value;
    this.setData({ content: value, contentLength: value.length });
  },

  updateContentLength: function () {
    this.setData({
      contentLength: this.data.content ? this.data.content.length : 0,
    });
  },

  /**
   * 提交记录
   * 1. 将临时照片保存到本地持久化存储
   * 2. 保存记录到 Storage
   */
  submitRecord: function () {
    var that = this;

    // 表单验证
    if (this.data.photos.length === 0 && !this.data.content.trim()) {
      wx.showToast({ title: '请至少上传一张照片或写点留言~', icon: 'none' });
      return;
    }

    if (this.data.content.length > this.data.maxContentLength) {
      wx.showToast({ title: '留言不能超过' + this.data.maxContentLength + '字', icon: 'none' });
      return;
    }

    if (this.data.isSubmitting) return;

    this.setData({ isSubmitting: true });
    wx.showLoading({ title: '保存中...', mask: true });

    // 有照片：先持久化到本地文件系统
    if (this.data.photos.length > 0) {
      this.savePhotosToLocal();
    } else {
      this.saveRecord([]);
    }
  },

  /**
   * 将临时照片复制到本地持久化存储
   * 使用 FileSystemManager.saveFile 确保照片在应用重启后仍可访问
   */
  savePhotosToLocal: function () {
    var that = this;
    var fs = wx.getFileSystemManager();
    var photos = this.data.photos;
    var savedPaths = [];
    var failCount = 0;

    // 逐张保存
    function saveOne(index) {
      if (index >= photos.length) {
        // 全部处理完毕
        if (savedPaths.length === 0) {
          wx.hideLoading();
          that.setData({ isSubmitting: false });
          wx.showToast({ title: '照片保存失败，请重试', icon: 'none' });
          return;
        }
        if (failCount > 0) {
          wx.showToast({
            title: failCount + ' 张保存失败，保留成功的 ' + savedPaths.length + ' 张',
            icon: 'none',
            duration: 2000,
          });
        }
        that.saveRecord(savedPaths);
        return;
      }

      var photo = photos[index];

      // 如果已经持久化过（用户删了又加），直接使用
      if (photo.saved) {
        savedPaths.push(photo.path);
        saveOne(index + 1);
        return;
      }

      // 将临时文件复制到持久存储目录
      fs.saveFile({
        tempFilePath: photo.path,
        success: function (res) {
          console.log('[存图] 第' + (index + 1) + '张成功:', res.savedFilePath);
          savedPaths.push(res.savedFilePath);
          saveOne(index + 1);
        },
        fail: function (err) {
          console.error('[存图] 第' + (index + 1) + '张失败:', err);
          failCount++;
          // 失败时保留临时路径作为回退（至少本次会话还能看）
          savedPaths.push(photo.path);
          saveOne(index + 1);
        }
      });
    }

    saveOne(0);
  },

  /**
   * 保存记录到本地 Storage
   * @param {string[]} photoPaths - 本地持久化照片路径
   */
  saveRecord: function (photoPaths) {
    var that = this;

    try {
      var records = wx.getStorageSync('records') || [];

      var record = {
        _id: 'r_' + Date.now() + '_' + Math.random().toString(36).substr(2, 6),
        content: this.data.content.trim(),
        photos: photoPaths,
        photoCount: photoPaths.length,
        createTime: that.getSelectedTimestamp(),
      };

      records.unshift(record);
      wx.setStorageSync('records', records);

      wx.hideLoading();
      that.setData({ isSubmitting: false });

      wx.showToast({ title: '记录成功 💕', icon: 'success', duration: 1500 });

      setTimeout(function () {
        wx.switchTab({ url: '/pages/index/index' });
      }, 1200);
    } catch (e) {
      console.error('[保存] 失败:', e);
      wx.hideLoading();
      that.setData({ isSubmitting: false });
      wx.showToast({ title: '保存失败，请重试', icon: 'none' });
    }
  },

  /**
   * 重置表单
   */
  resetForm: function () {
    var that = this;
    wx.showModal({
      title: '确认清空',
      content: '确定要清空当前编辑的内容吗？',
      confirmColor: '#FF6B81',
      success: function (res) {
        if (res.confirm) {
          // 清理已持久化的临时照片
          that.data.photos.forEach(function (p) {
            if (p.saved) {
              try { wx.getFileSystemManager().unlinkSync(p.path); } catch (e) {}
            }
          });
          that.setData({ photos: [], content: '', contentLength: 0 });
            // 重置日期为当前时间
            var now = new Date();
            var year = now.getFullYear();
            var month = pad(now.getMonth() + 1);
            var day = pad(now.getDate());
            var hour = pad(now.getHours());
            var minute = pad(now.getMinutes());
            that.setData({
              selectedDate: year + '-' + month + '-' + day,
              selectedTime: hour + ':' + minute,
              displayDate: year + '年' + month + '月' + day + '日 ' + hour + ':' + minute,
            });
        }
      }
    });
  },

});

function pad(n) {
  return n < 10 ? '0' + n : '' + n;
}
