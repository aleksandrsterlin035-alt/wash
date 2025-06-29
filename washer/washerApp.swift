//
//  washerApp.swift
//  washer
//
//  Created by Александр Стерлин on 29.06.2025.
//

import SwiftUI

@main
struct washerApp: App {
    let persistenceController = PersistenceController.shared

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environment(\.managedObjectContext, persistenceController.container.viewContext)
        }
    }
}
