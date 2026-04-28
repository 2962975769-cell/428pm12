const app = getApp()

Page({
  data: {
    userInfo: null,
    memberProfile: null,
    balance: null,
    isLoggedIn: false,
    menuItems: [
      [
        { icon: '📋', name: '我的订单', key: 'orders', badge: null },
        { icon: '💰', name: '我的钱包', key: 'wallet', badge: null },
        { icon: '🎫', name: '优惠券', key: 'coupons', badge: null },
        { icon: '⭐', name: '我的收藏', key: 'favorites', badge: null }
      ],
      [
        { icon: '👤', name: '会员中心', key: 'member', badge: null },
        { icon: '📝', name: '我的评价', key: 'reviews', badge: null },
        { icon: '📍', name: '收货地址', key: 'addresses', badge: null },
        { icon: '🔔', name: '消息通知', key: 'notifications', badge: null }
      ],
      [
        { icon: '♿', name: '无障碍设置', key: 'accessibility', badge: null },
        { icon: '⚙️', name: '设置', key: 'settings', badge: null },
        { icon: '❓', name: '帮助与反馈', key: 'help', badge: null }
      ]
    ],
    orderTabs: [
      { key: 'pending', name: '待支付', icon: '💳', count: 0 },
      { key: 'processing', name: '待收货', icon: '🚚', count: 0 },
      { key: 'review', name: '待评价', icon: '⭐', count: 0 },
      { key: 'service', name: '售后', icon: '🛠️', count: 0 }
    ]
  },

  onLoad: function (options) {
    this.checkLoginStatus()
  },

  onShow: function () {
    this.getTabBar().setActive(4)
    this.checkLoginStatus()
  },

  checkLoginStatus: function () {
    const token = app.globalData.token
    const userInfo = app.globalData.userInfo
    
    if (token && userInfo) {
      this.setData({ isLoggedIn: true, userInfo })
      this.loadMemberData()
      this.loadBalance()
      this.loadNotificationBadge()
    } else {
      this.setData({ isLoggedIn: false, userInfo: null })
    }
  },

  loadMemberData: async function () {
    try {
      const res = await app.request({
        url: '/users/member-profiles/',
        method: 'GET'
      })
      
      this.setData({ memberProfile: res.results?.[0] || null })
    } catch (err) {
      console.error('加载会员数据失败', err)
    }
  },

  loadBalance: async function () {
    try {
      const res = await app.request({
        url: '/users/balance/',
        method: 'GET'
      })
      
      this.setData({ balance: res })
    } catch (err) {
      console.error('加载余额失败', err)
    }
  },

  loadNotificationBadge: async function () {
    try {
      const res = await app.request({
        url: '/notifications/my-notifications/unread-count/',
        method: 'GET'
      })
      
      const menuItems = [...this.data.menuItems]
      menuItems[1][3].badge = res.count > 0 ? res.count : null
      this.setData({ menuItems })
    } catch (err) {
      console.error('加载通知数量失败', err)
    }
  },

  onLoginTap: function () {
    wx.navigateTo({ url: '/pages/login/login' })
  },

  onMenuTap: function (e) {
    if (!this.data.isLoggedIn) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }

    const item = e.currentTarget.dataset.item
    const routes = {
      orders: '/pages/order/order',
      wallet: '/pages/wallet/wallet',
      coupons: '/pages/coupon/coupon',
      favorites: '/pages/favorites/favorites',
      member: '/pages/member/member',
      reviews: '/pages/review/review',
      addresses: '/pages/address/address',
      notifications: '/pages/notifications/notifications',
      accessibility: '/pages/accessibility/accessibility',
      settings: '/pages/settings/settings',
      help: '/pages/help/help'
    }

    if (routes[item.key]) {
      wx.navigateTo({ url: routes[item.key] })
    }
  },

  onOrderTabTap: function (e) {
    if (!this.data.isLoggedIn) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }

    const tab = e.currentTarget.dataset.tab
    wx.navigateTo({
      url: `/pages/order/order?tab=${tab.key}`
    })
  },

  onAvatarTap: function () {
    if (!this.data.isLoggedIn) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }

    wx.navigateTo({ url: '/pages/profile/profile' })
  },

  onRechargeTap: function () {
    if (!this.data.isLoggedIn) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }
    wx.navigateTo({ url: '/pages/recharge/recharge' })
  },

  onPointsTap: function () {
    if (!this.data.isLoggedIn) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }
    wx.navigateTo({ url: '/pages/points/points' })
  },

  onCouponsTap: function () {
    if (!this.data.isLoggedIn) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }
    wx.navigateTo({ url: '/pages/coupon/coupon' })
  },

  getMemberLevelInfo: function () {
    const profile = this.data.memberProfile
    if (!profile) return null

    return {
      levelName: profile.level?.name || '普通会员',
      levelIcon: profile.level?.icon || '',
      points: profile.available_points,
      totalPoints: profile.total_points,
      nextLevel: this.getNextLevel(profile.level),
      progress: this.getProgress(profile)
    }
  },

  getNextLevel: function (currentLevel) {
    if (!currentLevel) return null
    return 'VIP会员'
  },

  getProgress: function (profile) {
    if (!profile || !profile.level) return 0
    const nextLevelPoints = profile.level.min_points + 1000
    const currentPoints = profile.total_points
    return Math.min(100, (currentPoints / nextLevelPoints) * 100)
  },

  formatNumber: function (num) {
    if (num >= 10000) {
      return (num / 10000).toFixed(1) + 'w'
    }
    return num.toString()
  }
})
