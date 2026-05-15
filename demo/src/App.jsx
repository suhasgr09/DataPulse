import './index.css'
import Navbar from './components/Navbar'
import Hero from './components/Hero'
import InstallStrip from './components/InstallStrip'
import Features from './components/Features'
import HowItWorks from './components/HowItWorks'
import Connectors from './components/Connectors'
import InteractiveDemo from './components/InteractiveDemo'
import Footer from './components/Footer'

export default function App() {
  return (
    <>
      <Navbar />
      <Hero />
      <InstallStrip />
      <Features />
      <HowItWorks />
      <Connectors />
      <InteractiveDemo />
      <Footer />
    </>
  )
}
