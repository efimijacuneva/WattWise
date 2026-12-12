import { Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/States";

export default function NotFoundPage() {
  return (
    <Card>
      <EmptyState
        icon={Compass}
        title="Page not found"
        description="This address does not exist in WattWise."
        action={
          <Link to="/" className="text-sm font-medium text-teal-300 hover:text-teal-200">
            Go to the dashboard
          </Link>
        }
      />
    </Card>
  );
}
