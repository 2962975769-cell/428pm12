const app = getApp()

Page({
  data: {
    phone: '',
    code: '',
    password: '',
    confirmPassword: '',
    loginType: 'code',
    isRegister: false,
    countdown: 0,
    loading: false,
    agreeProtocol: true
  },

  onLoad: function (options) {
    const type = options.type
    if (type === 'register') {
      this.setData({ isRegister: true })
    }
  },

  onPhoneInput: function (e) {
    this.setData({ phone: e.detail.value })
  },

  onCodeInput: function (e) {
    this.setData({ code: e.detail.value })
  },

  onPasswordInput: function (e) {
    this.setData({ password: e.detail.value })
  },

  onConfirmPasswordInput: function (e) {
    this.setData({ confirmPassword: e.detail.value })
  },

  onLoginTypeChange: function (e) {
    const type = e.currentTarget.dataset.type
    this.setData({ loginType: type })
  },

  onAgreeChange: function (e) {
    this.setData({ agreeProtocol: !this.data.agreeProtocol })
  },

  sendCode: function () {
    const phone = this.data.phone
    
    if (!phone) {
      app.showToast({ title: '请输入手机号' })
      return
    }
    
    if (!/^1[3-9]\d{9}$/.test(phone)) {
      app.showToast({ title: '手机号格式不正确' })
      return
    }
    
    if (this.data.countdown > 0) {
      return
    }
    
    app.request({
      url: '/users/auth/send-code/',
      method: 'POST',
      data: { phone: phone, type: this.data.isRegister ? 'register' : 'login' },
      needAuth: false
    }).then(res => {
      app.showToast({ title: '验证码已发送', icon: 'success' })
      
      this.setData({ countdown: 60 })
      const timer = setInterval(() => {
        const countdown = this.data.countdown - 1
        this.setData({ countdown })
        if (countdown <= 0) {
          clearInterval(timer)
        }
      }, 1000)
    }).catch(err => {
      app.showToast({ title: err.message || '发送失败' })
    })
  },

  doLogin: async function () {
    const { phone, code, password, loginType, isRegister } = this.data
    
    if (!phone) {
      app.showToast({ title: '请输入手机号' })
      return
    }
    
    if (!/^1[3-9]\d{9}$/.test(phone)) {
      app.showToast({ title: '手机号格式不正确' })
      return
    }
    
    if (isRegister) {
      await this.doRegister()
      return
    }
    
    if (loginType === 'code') {
      if (!code) {
        app.showToast({ title: '请输入验证码' })
        return
      }
      
      this.setData({ loading: true })
      
      try {
        const res = await app.phoneLogin(phone, code, null)
        
        app.showToast({ title: '登录成功', icon: 'success' })
        
        setTimeout(() => {
          wx.navigateBack()
        }, 1500)
      } catch (err) {
        app.showToast({ title: err.message || '登录失败' })
      } finally {
        this.setData({ loading: false })
      }
    } else {
      if (!password) {
        app.showToast({ title: '请输入密码' })
        return
      }
      
      this.setData({ loading: true })
      
      try {
        const res = await app.phoneLogin(phone, null, password)
        
        app.showToast({ title: '登录成功', icon: 'success' })
        
        setTimeout(() => {
          wx.navigateBack()
        }, 1500)
      } catch (err) {
        app.showToast({ title: err.message || '登录失败' })
      } finally {
        this.setData({ loading: false })
      }
    }
  },

  doRegister: async function () {
    const { phone, code, password, confirmPassword, agreeProtocol } = this.data
    
    if (!code) {
      app.showToast({ title: '请输入验证码' })
      return
    }
    
    if (!password) {
      app.showToast({ title: '请输入密码' })
      return
    }
    
    if (password.length < 6) {
      app.showToast({ title: '密码至少6位' })
      return
    }
    
    if (password !== confirmPassword) {
      app.showToast({ title: '两次密码不一致' })
      return
    }
    
    if (!agreeProtocol) {
      app.showToast({ title: '请同意用户协议' })
      return
    }
    
    this.setData({ loading: true })
    
    try {
      const res = await app.request({
        url: '/users/auth/register/',
        method: 'POST',
        data: {
          phone,
          password,
          confirm_password: confirmPassword,
          code
        },
        needAuth: false
      })
      
      app.globalData.token = res.access
      app.globalData.userInfo = res.user
      
      wx.setStorageSync('token', res.access)
      wx.setStorageSync('refreshToken', res.refresh)
      wx.setStorageSync('userInfo', res.user)
      
      app.showToast({ title: '注册成功', icon: 'success' })
      
      setTimeout(() => {
        wx.navigateBack()
      }, 1500)
    } catch (err) {
      app.showToast({ title: err.message || '注册失败' })
    } finally {
      this.setData({ loading: false })
    }
  },

  wechatLogin: function () {
    if (!this.data.agreeProtocol) {
      app.showToast({ title: '请先同意用户协议' })
      return
    }
    
    this.setData({ loading: true })
    
    wx.login({
      success: (res) => {
        if (res.code) {
          app.login().then(() => {
            app.showToast({ title: '登录成功', icon: 'success' })
            
            setTimeout(() => {
              wx.navigateBack()
            }, 1500)
          }).catch(err => {
            app.showToast({ title: err.message || '登录失败' })
          }).finally(() => {
            this.setData({ loading: false })
          })
        } else {
          app.showToast({ title: '登录失败' })
          this.setData({ loading: false })
        }
      },
      fail: () => {
        app.showToast({ title: '登录失败' })
        this.setData({ loading: false })
      }
    })
  },

  toggleRegister: function () {
    this.setData({ isRegister: !this.data.isRegister })
  },

  onProtocolTap: function () {
    wx.navigateTo({ url: '/pages/protocol/protocol' })
  },

  onPrivacyTap: function () {
    wx.navigateTo({ url: '/pages/privacy/privacy' })
  }
})
