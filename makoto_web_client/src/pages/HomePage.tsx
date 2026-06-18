import { Link } from 'react-router-dom'
import { Button } from '../components/ui/Button'
import { ArrowRight, Bot, Zap, Shield } from 'lucide-react'
import { useTranslation } from 'react-i18next'

export function HomePage() {
  const { t } = useTranslation()
  return (
    <div className="container mx-auto px-4 py-8 md:py-16">
      {/* Hero Section */}
      <section className="text-center mb-12 md:mb-24">
        <h1 className="text-3xl md:text-5xl font-bold mb-4 md:mb-6 bg-gradient-to-r from-primary to-primary/60 bg-clip-text text-transparent">
          {t('home.title')}
        </h1>
        <p className="text-base md:text-xl text-muted-foreground mb-6 md:mb-8 max-w-2xl mx-auto px-4">
          {t('home.subtitle')}
        </p>
        <div className="flex flex-col sm:flex-row gap-3 sm:gap-4 justify-center px-4">
          <Link to="/chat" className="w-full sm:w-auto">
            <Button size="lg" className="gap-2 w-full sm:w-auto">
              {t('home.tryNow')} <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
          <Link to="/why-makoto" className="w-full sm:w-auto">
            <Button size="lg" variant="outline" className="w-full sm:w-auto">
              {t('home.learnMore')}
            </Button>
          </Link>
        </div>
      </section>

      {/* Features Section */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6 md:gap-8 mb-12 md:mb-24">
        <div className="text-center p-6 rounded-lg border bg-card">
          <div className="w-12 h-12 bg-primary/10 rounded-full flex items-center justify-center mx-auto mb-4">
            <Bot className="h-6 w-6 text-primary" />
          </div>
          <h3 className="text-lg font-semibold mb-2">{t('home.feature1Title')}</h3>
          <p className="text-muted-foreground">
            {t('home.feature1Desc')}
          </p>
        </div>
        <div className="text-center p-6 rounded-lg border bg-card">
          <div className="w-12 h-12 bg-primary/10 rounded-full flex items-center justify-center mx-auto mb-4">
            <Zap className="h-6 w-6 text-primary" />
          </div>
          <h3 className="text-lg font-semibold mb-2">{t('home.feature2Title')}</h3>
          <p className="text-muted-foreground">
            {t('home.feature2Desc')}
          </p>
        </div>
        <div className="text-center p-6 rounded-lg border bg-card">
          <div className="w-12 h-12 bg-primary/10 rounded-full flex items-center justify-center mx-auto mb-4">
            <Shield className="h-6 w-6 text-primary" />
          </div>
          <h3 className="text-lg font-semibold mb-2">{t('home.feature3Title')}</h3>
          <p className="text-muted-foreground">
            {t('home.feature3Desc')}
          </p>
        </div>
      </section>

      {/* CTA Section */}
      <section className="text-center bg-muted/50 rounded-lg p-8 md:p-12">
        <h2 className="text-2xl md:text-3xl font-bold mb-3 md:mb-4">{t('home.ctaTitle')}</h2>
        <p className="text-muted-foreground mb-4 md:mb-6 text-sm md:text-base">
          {t('home.ctaDesc')}
        </p>
        <Link to="/chat">
          <Button size="lg" className="w-full sm:w-auto">{t('home.startChatting')}</Button>
        </Link>
      </section>
    </div>
  )
}