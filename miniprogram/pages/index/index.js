const app = getApp()

Page({
  data: {
    banners: [],
    categories: [],
    hotRestaurants: [],
    personalizedDishes: [],
    hotDishes: [],
    newDishes: [],
    location: null,
    address: '定位中...',
    searchKeyword: '',
    loading: true,
    hasNotification: false,
    isRefreshing: false
  },

  onLoad: function (options) {
    this.initPage()
  },

  onShow: function () {
    this.checkNotification()
    this.loadPersonalizedRecommendations()
  },

  onPullDownRefresh: function () {
    this.setData({ isRefreshing: true })
    this.initPage().then(() => {
      wx.stopPullDownRefresh()
      this.setData({ isRefreshing: false })
    })
  },

  initPage: async function () {
    try {
      await this.getLocation()
      await Promise.all([
        this.loadBanners(),
        this.loadCategories(),
        this.loadHotRestaurants(),
        this.loadHotDishes(),
        this.loadNewDishes()
      ])
    } catch (err) {
      console.error('初始化页面失败', err)
    } finally {
      this.setData({ loading: false })
    }
  },

  getLocation: function () {
    return new Promise((resolve, reject) => {
      const location = app.globalData.location
      if (location) {
        this.setData({ location, address: '当前位置' })
        resolve(location)
        return
      }

      app.getLocation().then(location => {
        this.setData({ location, address: '当前位置' })
        resolve(location)
      }).catch(err => {
        this.setData({ address: '获取位置失败' })
        reject(err)
      })
    })
  },

  loadBanners: function () {
    const mockBanners = [
      { id: 1, image: 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=delicious%20food%20banner%20Chinese%20restaurant&image_size=landscape_16_9', title: '新用户专享', link: '' },
      { id: 2, image: 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=food%20delivery%20promotion%20banner&image_size=landscape_16_9', title: '满减活动', link: '' },
      { id: 3, image: 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=restaurant%20membership%20benefits%20banner&image_size=landscape_16_9', title: '会员福利', link: '' }
    ]
    this.setData({ banners: mockBanners })
    return Promise.resolve()
  },

  loadCategories: function () {
    const mockCategories = [
      { id: 1, name: '中餐', icon: '🍜', color: '#FF6B35' },
      { id: 2, name: '西餐', icon: '🍕', color: '#1890FF' },
      { id: 3, name: '日料', icon: '🍣', color: '#FA8C16' },
      { id: 4, name: '韩餐', icon: '🍖', color: '#F5222D' },
      { id: 5, name: '快餐', icon: '🍔', color: '#FAAD14' },
      { id: 6, name: '甜品', icon: '🍰', color: '#EB2F96' },
      { id: 7, name: '饮品', icon: '🥤', color: '#52C41A' },
      { id: 8, name: '更多', icon: '➕', color: '#8C8C8C' }
    ]
    this.setData({ categories: mockCategories })
    return Promise.resolve()
  },

  loadHotRestaurants: function () {
    return app.request({
      url: '/restaurants/nearby/',
      method: 'GET',
      needAuth: false
    }).then(res => {
      this.setData({ hotRestaurants: res.results || [] })
    }).catch(err => {
      console.log('加载商家失败', err)
      const mockRestaurants = [
        { id: 1, name: '老北京烤鸭店', logo: '', rating: 4.8, sales_count: 1234, delivery_fee: 3, min_order_amount: 20, distance: '1.2km' },
        { id: 2, name: '川味小馆', logo: '', rating: 4.7, sales_count: 856, delivery_fee: 0, min_order_amount: 30, distance: '0.8km' },
        { id: 3, name: '日式料理·樱花', logo: '', rating: 4.9, sales_count: 567, delivery_fee: 5, min_order_amount: 50, distance: '2.1km' }
      ]
      this.setData({ hotRestaurants: mockRestaurants })
    })
  },

  loadPersonalizedRecommendations: function () {
    if (!app.globalData.token) return

    app.request({
      url: '/menus/recommend/personalized/',
      method: 'GET'
    }).then(res => {
      this.setData({ personalizedDishes: res.recommendations || [] })
    }).catch(err => {
      console.log('加载个性化推荐失败', err)
    })
  },

  loadHotDishes: function () {
    return app.request({
      url: '/menus/recommend/popular/',
      method: 'GET',
      data: { limit: 6 },
      needAuth: false
    }).then(res => {
      this.setData({ hotDishes: res || [] })
    }).catch(err => {
      console.log('加载热门菜品失败', err)
      const mockDishes = [
        { id: 1, name: '招牌烤鸭', image: '', price: 88, sales_count: 567, restaurant_name: '老北京烤鸭店' },
        { id: 2, name: '麻辣香锅', image: '', price: 58, sales_count: 432, restaurant_name: '川味小馆' },
        { id: 3, name: '三文鱼刺身', image: '', price: 78, sales_count: 321, restaurant_name: '日式料理·樱花' },
        { id: 4, name: '红烧肉', image: '', price: 48, sales_count: 289, restaurant_name: '老北京烤鸭店' },
        { id: 5, name: '麻婆豆腐', image: '', price: 28, sales_count: 256, restaurant_name: '川味小馆' },
        { id: 6, name: '寿司拼盘', image: '', price: 68, sales_count: 198, restaurant_name: '日式料理·樱花' }
      ]
      this.setData({ hotDishes: mockDishes })
    })
  },

  loadNewDishes: function () {
    return app.request({
      url: '/menus/recommend/new/',
      method: 'GET',
      data: { limit: 4 },
      needAuth: false
    }).then(res => {
      this.setData({ newDishes: res || [] })
    }).catch(err => {
      console.log('加载新品失败', err)
    })
  },

  checkNotification: function () {
    if (!app.globalData.token) return

    app.request({
      url: '/notifications/my-notifications/unread-count/',
      method: 'GET'
    }).then(res => {
      this.setData({ hasNotification: res.count > 0 })
    }).catch(err => {
      console.log('检查通知失败', err)
    })
  },

  onBannerTap: function (e) {
    const banner = e.currentTarget.dataset.banner
    if (banner.link) {
      wx.navigateTo({ url: banner.link })
    }
  },

  onCategoryTap: function (e) {
    const category = e.currentTarget.dataset.category
    wx.navigateTo({
      url: `/pages/menu/menu?category=${category.id}&name=${category.name}`
    })
  },

  onRestaurantTap: function (e) {
    const restaurant = e.currentTarget.dataset.restaurant
    wx.navigateTo({
      url: `/pages/restaurant/restaurant?id=${restaurant.id}`
    })
  },

  onDishTap: function (e) {
    const dish = e.currentTarget.dataset.dish
    wx.navigateTo({
      url: `/pages/menu/menu?dish_id=${dish.id}`
    })
  },

  onSearchInput: function (e) {
    this.setData({ searchKeyword: e.detail.value })
  },

  onSearch: function () {
    const keyword = this.data.searchKeyword
    if (!keyword.trim()) return

    wx.navigateTo({
      url: `/pages/menu/menu?keyword=${encodeURIComponent(keyword)}`
    })
  },

  onLocationTap: function () {
    wx.chooseLocation({
      success: (res) => {
        this.setData({
          address: res.name || res.address,
          location: {
            latitude: res.latitude,
            longitude: res.longitude
          }
        })
        app.globalData.location = {
          latitude: res.latitude,
          longitude: res.longitude
        }
        this.loadHotRestaurants()
      }
    })
  },

  onNotificationTap: function () {
    wx.navigateTo({ url: '/pages/notification/notification' })
  },

  onScanQRCode: function () {
    wx.scanCode({
      success: (res) => {
        console.log('扫码结果', res)
        if (res.result.includes('restaurant')) {
          const id = res.result.match(/id=(\d+)/)?.[1]
          if (id) {
            wx.navigateTo({ url: `/pages/restaurant/restaurant?id=${id}` })
          }
        }
      }
    })
  }
})
