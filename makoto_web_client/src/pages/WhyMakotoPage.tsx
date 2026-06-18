import { Link } from 'react-router-dom'
import { Button } from '../components/ui/Button'
import { CheckCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'

export function WhyMakotoPage() {
  const { t } = useTranslation()

  const features = [
    {
      title: t('whyMakoto.feature1Title'),
      description: t('whyMakoto.feature1Desc'),
    },
    {
      title: t('whyMakoto.feature2Title'),
      description: t('whyMakoto.feature2Desc'),
    },
    {
      title: t('whyMakoto.feature3Title'),
      description: t('whyMakoto.feature3Desc'),
    },
    {
      title: t('whyMakoto.feature4Title'),
      description: t('whyMakoto.feature4Desc'),
    },
    {
      title: t('whyMakoto.feature5Title'),
      description: t('whyMakoto.feature5Desc'),
    },
    {
      title: t('whyMakoto.feature6Title'),
      description: t('whyMakoto.feature6Desc'),
    },
  ]
  return (
    <div className="container mx-auto px-4 py-8 md:py-16">
      {/* Header */}
      <section className="text-center mb-8 md:mb-16">
        <h1 className="text-2xl md:text-4xl font-bold mb-3 md:mb-4">{t('whyMakoto.title')}</h1>
        <p className="text-base md:text-xl text-muted-foreground max-w-2xl mx-auto px-2">
          {t('whyMakoto.subtitle')}
        </p>
      </section>

      {/* Features Grid */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4 md:gap-8 mb-8 md:mb-16">
        {features.map((feature, index) => (
          <div key={index} className="flex gap-4 p-6 rounded-lg border bg-card">
            <CheckCircle className="h-6 w-6 text-primary flex-shrink-0 mt-1" />
            <div>
              <h3 className="text-lg font-semibold mb-2">{feature.title}</h3>
              <p className="text-muted-foreground">{feature.description}</p>
            </div>
          </div>
        ))}
      </section>

      {/* Technical Details */}
      <section className="bg-muted/50 rounded-lg p-6 md:p-8 mb-8 md:mb-16">
        <h2 className="text-2xl font-bold mb-4">{t('whyMakoto.techTitle')}</h2>
        <div className="grid md:grid-cols-3 gap-6">
          <div>
            <h3 className="font-semibold mb-2">{t('whyMakoto.tech1Title')}</h3>
            <p className="text-sm text-muted-foreground">
              {t('whyMakoto.tech1Desc')}
            </p>
          </div>
          <div>
            <h3 className="font-semibold mb-2">{t('whyMakoto.tech2Title')}</h3>
            <p className="text-sm text-muted-foreground">
              {t('whyMakoto.tech2Desc')}
            </p>
          </div>
          <div>
            <h3 className="font-semibold mb-2">{t('whyMakoto.tech3Title')}</h3>
            <p className="text-sm text-muted-foreground">
              {t('whyMakoto.tech3Desc')}
            </p>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="text-center">
        <h2 className="text-3xl font-bold mb-4">{t('whyMakoto.ctaTitle')}</h2>
        <p className="text-muted-foreground mb-6">
          {t('whyMakoto.ctaDesc')}
        </p>
        <Link to="/chat">
          <Button size="lg">{t('whyMakoto.tryNow')}</Button>
        </Link>
      </section>
    </div>
  )
}