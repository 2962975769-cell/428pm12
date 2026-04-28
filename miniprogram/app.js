App({
  globalData: {
    userInfo: null,
    token: null,
    baseUrl: 'http://localhost:8000/api/v1',
    cart: [],
    currentRestaurant: null,
    location: null,
    accessibilityMode: 'normal',
    offlineOrders: []
  },

  onLaunch: function () {
    this.loadOfflineOrders()
    this.loadAccessibilitySettings()
    this.checkLoginStatus()
    this.getLocation()
  },

  onShow: function () {
    this.syncOfflineOrders()
  },

  checkLoginStatus: function () {
    const token = wx.getStorageSync('token')
    if (token) {
      this.globalData.token = token
      this.getUserInfo()
    }
  },

  login: function () {
    return new Promise((resolve, reject) => {
      wx.login({
        success: (res) => {
          if (res.code) {
            this.request({
              url: '/users/auth/wechat-login/',
              method: 'POST',
              data: { code: res.code },
              needAuth: false
            }).then(result => {
              this.globalData.token = result.access
              this.globalData.userInfo = result.user
              wx.setStorageSync('token', result.access)
              wx.setStorageSync('refreshToken', result.refresh)
              wx.setStorageSync('userInfo', result.user)
              resolve(result)
            }).catch(err => {
              reject(err)
            })
          } else {
            reject(new Error('登录失败'))
          }
        },
        fail: reject
      })
    })
  },

  phoneLogin: function (phone, code, password) {
    return this.request({
      url: '/users/auth/phone-login/',
      method: 'POST',
      data: { phone, code, password },
      needAuth: false
    }).then(result => {
      this.globalData.token = result.access
      this.globalData.userInfo = result.user
      wx.setStorageSync('token', result.access)
      wx.setStorageSync('refreshToken', result.refresh)
      wx.setStorageSync('userInfo', result.user)
      return result
    })
  },

  getUserInfo: function () {
    return this.request({
      url: '/users/me/',
      method: 'GET'
    }).then(result => {
      this.globalData.userInfo = result
      wx.setStorageSync('userInfo', result)
      return result
    })
  },

  getLocation: function () {
    return new Promise((resolve, reject) => {
      wx.getLocation({
        type: 'gcj02',
        success: (res) => {
          this.globalData.location = {
            latitude: res.latitude,
            longitude: res.longitude
          }
          resolve(res)
        },
        fail: (err) => {
          console.log('获取位置失败', err)
          this.globalData.location = {
            latitude: 39.9042,
            longitude: 116.4074
          }
          resolve(this.globalData.location)
        }
      })
    })
  },

  request: function (options) {
    const { url, method = 'GET', data = {}, needAuth = true } = options
    
    return new Promise((resolve, reject) => {
      const header = {
        'Content-Type': 'application/json'
      }

      if (needAuth && this.globalData.token) {
        header['Authorization'] = `Bearer ${this.globalData.token}`
      }

      if (this.globalData.accessibilityMode !== 'normal') {
        header['Accessibility-Mode'] = this.globalData.accessibilityMode
      }

      wx.request({
        url: this.globalData.baseUrl + url,
        method,
        data,
        header,
        success: (res) => {
          if (res.statusCode === 200 || res.statusCode === 201) {
            resolve(res.data)
          } else if (res.statusCode === 401) {
            this.refreshToken().then(() => {
              this.request(options).then(resolve).catch(reject)
            }).catch(() => {
              this.logout()
              reject(new Error('登录已过期'))
            })
          } else {
            const error = new Error(res.data?.detail || res.data?.error || '请求失败')
            error.statusCode = res.statusCode
            error.data = res.data
            reject(error)
          }
        },
        fail: (err) => {
          if (options.allowOffline && method === 'POST' && url.includes('/orders/')) {
            this.saveOfflineOrder(data)
            resolve({ offline: true, message: '订单已保存，将在网络恢复后同步' })
          } else {
            reject(new Error('网络请求失败'))
          }
        }
      })
    })
  },

  refreshToken: function () {
    const refreshToken = wx.getStorageSync('refreshToken')
    if (!refreshToken) {
      return Promise.reject()
    }

    return this.request({
      url: '/auth/token/refresh/',
      method: 'POST',
      data: { refresh: refreshToken },
      needAuth: false
    }).then(result => {
      this.globalData.token = result.access
      wx.setStorageSync('token', result.access)
      return result
    })
  },

  logout: function () {
    this.globalData.token = null
    this.globalData.userInfo = null
    wx.removeStorageSync('token')
    wx.removeStorageSync('refreshToken')
    wx.removeStorageSync('userInfo')
  },

  getCart: function () {
    return this.globalData.cart
  },

  setCart: function (cart) {
    this.globalData.cart = cart
    wx.setStorageSync('cart', cart)
  },

  addToCart: function (item) {
    const cart = [...this.globalData.cart]
    const existingIndex = cart.findIndex(i => 
      i.dish_id === item.dish_id && 
      JSON.stringify(i.selected_options) === JSON.stringify(item.selected_options)
    )

    if (existingIndex >= 0) {
      cart[existingIndex].quantity += item.quantity || 1
    } else {
      cart.push({
        ...item,
        id: Date.now(),
        quantity: item.quantity || 1
      })
    }

    this.setCart(cart)
    return cart
  },

  removeFromCart: function (itemId) {
    const cart = this.globalData.cart.filter(i => i.id !== itemId)
    this.setCart(cart)
    return cart
  },

  updateCartItem: function (itemId, quantity) {
    const cart = [...this.globalData.cart]
    const index = cart.findIndex(i => i.id === itemId)
    if (index >= 0) {
      if (quantity <= 0) {
        cart.splice(index, 1)
      } else {
        cart[index].quantity = quantity
      }
      this.setCart(cart)
    }
    return cart
  },

  clearCart: function () {
    this.globalData.cart = []
    wx.removeStorageSync('cart')
  },

  getCartTotal: function () {
    return this.globalData.cart.reduce((total, item) => {
      return total + (item.price * item.quantity)
    }, 0)
  },

  getCartCount: function () {
    return this.globalData.cart.reduce((total, item) => {
      return total + item.quantity
    }, 0)
  },

  loadAccessibilitySettings: function () {
    const mode = wx.getStorageSync('accessibilityMode')
    if (mode) {
      this.globalData.accessibilityMode = mode
    }
  },

  setAccessibilityMode: function (mode) {
    this.globalData.accessibilityMode = mode
    wx.setStorageSync('accessibilityMode', mode)
  },

  loadOfflineOrders: function () {
    const orders = wx.getStorageSync('offlineOrders') || []
    this.globalData.offlineOrders = orders
  },

  saveOfflineOrder: function (orderData) {
    const order = {
      offline_id: `OFFLINE_${Date.now()}`,
      order_data: orderData,
      created_at: new Date().toISOString(),
      sync_attempts: 0
    }
    this.globalData.offlineOrders.push(order)
    wx.setStorageSync('offlineOrders', this.globalData.offlineOrders)
    return order
  },

  syncOfflineOrders: function () {
    const pendingOrders = this.globalData.offlineOrders.filter(
      o => !o.synced_at
    )

    if (pendingOrders.length === 0) return

    pendingOrders.forEach(async (order, index) => {
      try {
        const result = await this.request({
          url: '/orders/offline/sync/',
          method: 'POST',
          data: {
            offline_id: order.offline_id,
            order_data: order.order_data
          }
        })

        if (result.synced) {
          this.globalData.offlineOrders[index].synced_at = new Date().toISOString()
          this.globalData.offlineOrders[index].synced_order = result
          wx.setStorageSync('offlineOrders', this.globalData.offlineOrders)
        }
      } catch (err) {
        console.log('同步离线订单失败', err)
        this.globalData.offlineOrders[index].sync_attempts += 1
      }
    })
  },

  showToast: function (options) {
    const { title, icon = 'none', duration = 2000 } = options
    
    if (this.globalData.accessibilityMode === 'screen_reader') {
      wx.setScreenBrightness({ value: 0.8 })
    }

    wx.showToast({
      title,
      icon,
      duration
    })
  },

  showLoading: function (title = '加载中...') {
    wx.showLoading({
      title,
      mask: true
    })
  },

  hideLoading: function () {
    wx.hideLoading()
  },

  showModal: function (options) {
    return new Promise((resolve) => {
      wx.showModal({
        title: options.title || '提示',
        content: options.content || '',
        showCancel: options.showCancel !== false,
        cancelText: options.cancelText || '取消',
        confirmText: options.confirmText || '确定',
        success: (res) => {
          resolve(res.confirm)
        }
      })
    })
  },

  navigateTo: function (url) {
    if (this.globalData.accessibilityMode === 'screen_reader') {
      wx.vibrateShort()
    }
    wx.navigateTo({ url })
  },

  switchTab: function (url) {
    wx.switchTab({ url })
  },

  formatPrice: function (price) {
    return parseFloat(price).toFixed(2)
  },

  formatDate: function (date, format = 'YYYY-MM-DD HH:mm:ss') {
    const d = new Date(date)
    const year = d.getFullYear()
    const month = String(d.getMonth() + 1).padStart(2, '0')
    const day = String(d.getDate()).padStart(2, '0')
    const hours = String(d.getHours()).padStart(2, '0')
    const minutes = String(d.getMinutes()).padStart(2, '0')
    const seconds = String(d.getSeconds()).padStart(2, '0')

    return format
      .replace('YYYY', year)
      .replace('MM', month)
      .replace('DD', day)
      .replace('HH', hours)
      .replace('mm', minutes)
      .replace('ss', seconds)
  },

  debounce: function (func, wait) {
    let timeout
    return function executedFunction(...args) {
      const later = () => {
        clearTimeout(timeout)
        func(...args)
      }
      clearTimeout(timeout)
      timeout = setTimeout(later, wait)
    }
  },

  throttle: function (func, limit) {
    let inThrottle
    return function () {
      const args = arguments
      const context = this
      if (!inThrottle) {
        func.apply(context, args)
        inThrottle = true
        setTimeout(() => inThrottle = false, limit)
      }
    }
  }
})
