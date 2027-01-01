plugins { id("com.android.library") version "9.1.0" }

repositories {
    google()
    mavenCentral()
}

android {
    namespace = "example.cart"
    compileSdk = 36
    lint { fatal += "HardcodedText" }
    sourceSets["main"].manifest.srcFile("AndroidManifest.xml")
}

dependencies { testImplementation("junit:junit:4.13.2") }

// Doctor reads every new XML file as JUnit, including merged resources.
val cleanIntermediates by tasks.registering(Delete::class) {
    delete(layout.buildDirectory.dir("intermediates"))
}
tasks.withType<Test>().configureEach { finalizedBy(cleanIntermediates) }
