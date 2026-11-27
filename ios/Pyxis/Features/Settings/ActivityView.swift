// Activity: the audit log of every action Pyxis or the owner took, newest first, 15 per page (GET /audit).
// CC BY-SA 4.0.
import SwiftUI

struct ActivityView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Page(title: app.t("audit.title"), subtitle: app.t("audit.subtitle")) {
            Loaded({ try await $0.get("/audit?limit=500", as: [AuditEntry].self) }) { rows, _ in
                if rows.isEmpty {
                    Text(app.t("audit.empty")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
                } else {
                    PagedList(rows, pageSize: 15, name: "activity") { e in
                        HStack(alignment: .top, spacing: 12) {
                            Image(systemName: e.actor == "user" ? "person.fill" : "sparkles")
                                .font(.footnote)
                                .foregroundStyle(e.actor == "user" ? Color.ink : Color.verdigrisDeep)
                                .frame(width: 26, height: 26)
                                .background(e.actor == "user" ? Color.limestoneDeep : Color.accentSoft, in: Circle())
                                .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(app.t.pick(e.summary, e.summaryEl)).font(.subheadline).foregroundStyle(Color.ink)
                                    .fixedSize(horizontal: false, vertical: true)
                                Text("\(app.t(e.actor == "user" ? "audit.actor.user" : "audit.actor.system")) · \(Fmt.dateTime(e.createdAt, app.lang))")
                                    .font(.caption).foregroundStyle(Color.mutedInk)
                            }
                            Spacer(minLength: 0)
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 10)
                        .accessibilityElement(children: .combine)
                        .accessibilityIdentifier("activityRow")
                    }
                }
            }
        }
    }
}
